"""Document ingestion pipeline: safe handling, validation, quarantine, duplicates.

This module turns raw, **untrusted** document bytes into validated,
original-preserving evidence with full provenance, subject to the **rights
gate** and **explicit approval**, with **import preview** and **dry-run**.

Pipeline (no side effects until explicit commit)
------------------------------------------------
``preview_import(...)`` / ``dry_run`` -> inspect + report, mutate nothing.
``commit_import(preview, approval=...)`` -> apply: quarantine or import,
record provenance, register duplicates. Requires explicit approval.

Safe document handling
----------------------
* Content is **data, never instructions**; nothing in a document can grant
  approval, change rights, bypass the rights gate, or alter provenance.
* Nothing is executed; no eval/exec; no unsafe deserialisation; read-only.
* **Original preservation**: original bytes preserved unmodified + SHA-256;
  sanitised/extracted text is a separate derived artifact. See
  :mod:`temporal_engine.security` and :mod:`temporal_engine.evidence`.
* **Format detection**: magic bytes + extension + content sniffing; unknown /
  binary / executable formats are flagged and not silently accepted.
* **Validation**: produce a :class:`ValidationReport`; invalid docs are
  **quarantined**, never silently imported.
* **Quarantine**: suspicious/invalid docs held; release requires explicit
  :class:`~temporal_engine.security.Approval`.
* **Duplicate detection**: exact (SHA-256) + near-duplicate (normalised text /
  token similarity); configurable policy.
* **Rights gate**: a source must pass :func:`~temporal_engine.source_registry.check_rights`;
  prohibited/unknown/under-review blocked; owner-approval satisfied only by
  explicit approval; conditions surfaced.
* **Explicit approval**: committing requires an explicit
  :class:`~temporal_engine.security.Approval` (never inferred; never from
  document content); dry-run/preview require none.

No external dependencies. No real Egyptian (or any other) legal data; callers
supply synthetic records. Nothing asserts legal authority.
"""
from __future__ import annotations

import csv
import io
import json
import re
import threading
import uuid
import zipfile
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from typing import Iterable, Mapping, Sequence

from .domain import (
    HumanReviewStatus,
    RightsStatus,
    SourceDocument,
    SourceType,
    ValidationStatus,
    ensure_utc,
    utc_now,
)
from .evidence import (
    EvidenceProvenance,
    OriginalArtifact,
    ProvenanceAction,
    ProvenanceChain,
    build_evidence_provenance,
    normalized_text_hash,
    normalize_text_for_dedup,
    sha256_bytes,
    verify_sha256,
)
from .security import (
    DANGEROUS_EXTENSIONS,
    MAX_DOCUMENT_BYTES,
    Approval,
    ApprovalRequiredError,
    DangerousFinding,
    InjectionFinding,
    UnsafeContentError,
    UnsafeDocumentError,
    UnsafeFilenameError,
    UnsafeEncodingError,
    decode_text_bytes,
    enforce_size_limit,
    has_dangerous_extension,
    is_executable_content,
    is_probably_text,
    is_safe_filename,
    make_safe_document,
    safe_filename,
    sanitize_text,
    scan_for_dangerous_content,
    scan_for_instruction_injection,
)
from .source_registry import (
    RightsDecision,
    RightsGateDecision,
    SourceRegistry,
    check_rights,
)

__all__ = [
    # format detection
    "DocumentFormat",
    "FormatDetection",
    "detect_format",
    "is_safe_format",
    "SAFE_FORMATS",
    "UNSAFE_FORMATS",
    # validation
    "ValidationSeverity",
    "ValidationIssue",
    "ValidationReport",
    "validate_document",
    # quarantine
    "QuarantineReason",
    "QuarantineState",
    "QuarantineRecord",
    "QuarantineStore",
    # duplicates
    "DuplicateStatus",
    "DuplicatePolicy",
    "DuplicateCheck",
    "DuplicateDetector",
    "token_similarity",
    # import preview / dry-run / result
    "ImportStatus",
    "ImportPreview",
    "ImportResult",
    "preview_import",
    # ingestion
    "IngestionService",
    "IngestionError",
    "RightsDeniedError",
    "ValidationFailedError",
    "QuarantineError",
    # re-exports
    "Approval",
    "ApprovalRequiredError",
    "ValidationStatus",
    "RightsStatus",
    "RightsDecision",
    "RightsGateDecision",
    "OriginalArtifact",
    "EvidenceProvenance",
]


# ==========================================================================
# Format detection
# ==========================================================================
class DocumentFormat(str, Enum):
    """Detected document format. Unknown is explicit, never assumed safe."""

    EMPTY = "EMPTY"
    TEXT = "TEXT"
    MARKDOWN = "MARKDOWN"
    HTML = "HTML"
    XML = "XML"
    SVG = "SVG"
    JSON = "JSON"
    CSV = "CSV"
    TSV = "TSV"
    RTF = "RTF"
    PDF = "PDF"
    DOCX = "DOCX"
    XLSX = "XLSX"
    PPTX = "PPTX"
    ODT = "ODT"
    ODS = "ODS"
    ODP = "ODP"
    EPUB = "EPUB"
    ZIP = "ZIP"
    GZIP = "GZIP"
    TAR = "TAR"
    PNG = "PNG"
    JPEG = "JPEG"
    GIF = "GIF"
    WEBP = "WEBP"
    BMP = "BMP"
    TIFF = "TIFF"
    ICO = "ICO"
    UNKNOWN = "UNKNOWN"
    BINARY = "BINARY"
    EXECUTABLE = "EXECUTABLE"


# Formats considered safe to *handle* (not executed; still untrusted data).
SAFE_FORMATS = frozenset(
    {
        DocumentFormat.TEXT, DocumentFormat.MARKDOWN, DocumentFormat.HTML, DocumentFormat.XML,
        DocumentFormat.SVG, DocumentFormat.JSON, DocumentFormat.CSV, DocumentFormat.TSV,
        DocumentFormat.RTF, DocumentFormat.PDF, DocumentFormat.DOCX, DocumentFormat.XLSX,
        DocumentFormat.PPTX, DocumentFormat.ODT, DocumentFormat.ODS, DocumentFormat.ODP,
        DocumentFormat.EPUB,
    }
)
UNSAFE_FORMATS = frozenset(DocumentFormat) - SAFE_FORMATS

# Text-like formats we can sanitise/extract.
TEXT_FORMATS = frozenset(
    {
        DocumentFormat.TEXT, DocumentFormat.MARKDOWN, DocumentFormat.HTML, DocumentFormat.XML,
        DocumentFormat.SVG, DocumentFormat.JSON, DocumentFormat.CSV, DocumentFormat.TSV, DocumentFormat.RTF,
    }
)

_EXTENSION_MAP: Mapping[str, DocumentFormat] = {
    ".txt": DocumentFormat.TEXT, ".text": DocumentFormat.TEXT, ".md": DocumentFormat.MARKDOWN,
    ".markdown": DocumentFormat.MARKDOWN, ".html": DocumentFormat.HTML, ".htm": DocumentFormat.HTML,
    ".xhtml": DocumentFormat.HTML, ".xml": DocumentFormat.XML, ".svg": DocumentFormat.SVG,
    ".json": DocumentFormat.JSON, ".jsonl": DocumentFormat.JSON, ".ndjson": DocumentFormat.JSON,
    ".csv": DocumentFormat.CSV, ".tsv": DocumentFormat.TSV, ".rtf": DocumentFormat.RTF,
    ".pdf": DocumentFormat.PDF, ".docx": DocumentFormat.DOCX, ".xlsx": DocumentFormat.XLSX,
    ".pptx": DocumentFormat.PPTX, ".odt": DocumentFormat.ODT, ".ods": DocumentFormat.ODS,
    ".odp": DocumentFormat.ODP, ".epub": DocumentFormat.EPUB, ".zip": DocumentFormat.ZIP,
    ".gz": DocumentFormat.GZIP, ".tgz": DocumentFormat.GZIP, ".tar": DocumentFormat.TAR,
    ".png": DocumentFormat.PNG, ".jpg": DocumentFormat.JPEG, ".jpeg": DocumentFormat.JPEG,
    ".gif": DocumentFormat.GIF, ".webp": DocumentFormat.WEBP, ".bmp": DocumentFormat.BMP,
    ".tif": DocumentFormat.TIFF, ".tiff": DocumentFormat.TIFF, ".ico": DocumentFormat.ICO,
}


@dataclass(frozen=True)
class FormatDetection:
    """Result of :func:`detect_format`."""

    format: DocumentFormat
    confidence: float
    detected_by: str
    original_byte_length: int
    extension: str | None = None
    extension_match: bool = False
    declared_mime: str | None = None
    mismatch: bool = False
    safe: bool = False
    notes: tuple[str, ...] = ()

    @property
    def is_safe(self) -> bool:
        return self.safe

    @property
    def is_text(self) -> bool:
        return self.format in TEXT_FORMATS


def is_safe_format(fmt: DocumentFormat) -> bool:
    return fmt in SAFE_FORMATS


def _extension_of(filename: str | None) -> str | None:
    if not filename:
        return None
    name = filename.replace("\\", "/").split("/")[-1]
    if "." not in name:
        return None
    return "." + name.rsplit(".", 1)[1].lower()


def _looks_like_markdown(text: str) -> bool:
    t = text.lstrip()
    if t.startswith("#") and re.match(r"#{1,6}\s", t):
        return True
    if "```" in text or "~~~" in text:
        return True
    if re.search(r"(?m)^\s{0,3}#{1,6}\s+\S", text):
        return True
    if re.search(r"(?m)^\s{0,3}[-*+]\s+\S", text):
        return True
    if re.search(r"(?m)^\s{0,3}\d+\.\s+\S", text):
        return True
    if re.search(r"\[[^\]]+\]\([^)]+\)", text):
        return True
    if re.search(r"(\*\*|__)\S", text) and re.search(r"\S(\*\*|__)", text):
        return True
    if re.search(r"(?m)^\s*\|.*\|\s*$", text) and re.search(r"(?m)^\s*\|?\s*:?-{2,}", text):
        return True
    return False


def _looks_like_html(text: str) -> bool:
    t = text.lstrip().lower()
    if t.startswith("<!doctype html"):
        return True
    if "<html" in t or "<body" in t or "<head" in t:
        return True
    # several html tags
    tags = re.findall(r"<\s*(div|p|span|table|tr|td|a|ul|ol|li|h[1-6]|script|style|section|article)\b", t)
    return len(tags) >= 2


def _looks_like_xml(text: str) -> bool:
    t = text.lstrip()
    if t.startswith("<?xml"):
        return True
    if t.startswith("<!DOCTYPE"):
        return True
    m = re.match(r"<([A-Za-z_][\w.\-]*)\b[^>]*>", t)
    if not m:
        return False
    root = m.group(1).lower()
    if root in {"html", "svg", "script", "style", "!doctype"}:
        return False
    close = f"</{m.group(1)}>"
    return close.lower() in text.lower() or t.rstrip().endswith("/>")


def _looks_like_svg(text: str) -> bool:
    t = text.lstrip().lower()
    return "<svg" in t and "</svg>" in t or t.startswith("<svg")


def _try_json(text: str) -> bool:
    s = text.strip()
    if not s or s[0] not in "{[":
        return False
    try:
        json.loads(s)
        return True
    except (json.JSONDecodeError, ValueError):
        return False


def _try_delimited(text: str, delimiter: str) -> bool:
    s = text.strip("\n\r")
    if not s.strip():
        return False
    lines = [ln for ln in s.splitlines() if ln.strip() != ""]
    if not lines:
        return False
    if _looks_like_html(s) or _looks_like_markdown(s):
        return False
    try:
        rows = list(csv.reader(io.StringIO(s), delimiter=delimiter))
    except csv.Error:
        return False
    rows = [r for r in rows if r]
    if len(rows) < 1:
        return False
    widths = {len(r) for r in rows}
    # require consistent columns and at least 1 column; a single column with no delimiter is just text
    if len(widths) != 1:
        return False
    ncol = widths.pop()
    if ncol < 1:
        return False
    if delimiter not in s and ncol == 1:
        return False  # plain text, not really delimited
    return True


def _sniff_zip(data: bytes) -> DocumentFormat | None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
            mimetype = None
            if "mimetype" in names:
                try:
                    # B11: cap read; metadata-style classification, no extraction.
                    with zf.open("mimetype") as member:
                        raw_mimetype = member.read(512)
                    mimetype = raw_mimetype.decode("ascii", errors="ignore").strip()
                except Exception:
                    mimetype = None
    except (zipfile.BadZipFile, Exception):
        return None
    if "word/document.xml" in names or any(n.startswith("word/") for n in names):
        return DocumentFormat.DOCX
    if any(n.startswith("xl/") for n in names):
        return DocumentFormat.XLSX
    if any(n.startswith("ppt/") for n in names):
        return DocumentFormat.PPTX
    if mimetype:
        mapping = {
            "application/vnd.oasis.opendocument.text": DocumentFormat.ODT,
            "application/vnd.oasis.opendocument.spreadsheet": DocumentFormat.ODS,
            "application/vnd.oasis.opendocument.presentation": DocumentFormat.ODP,
            "application/epub+zip": DocumentFormat.EPUB,
        }
        if mimetype in mapping:
            return mapping[mimetype]
    if any(n.endswith("META-INF/container.xml") for n in names) and any(n.endswith(".opf") for n in names):
        return DocumentFormat.EPUB
    return DocumentFormat.ZIP


def detect_format(
    data: bytes,
    filename: str | None = None,
    declared_mime: str | None = None,
) -> FormatDetection:
    """Detect document format via magic bytes + extension + content sniffing.

    Original bytes are not modified.  Unknown/binary/executable are explicit
    and **not** marked safe.  ``mismatch`` flags extension/content disagreement.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise UnsafeDocumentError("detect_format expects bytes")
    raw = bytes(data)
    n = len(raw)
    ext = _extension_of(filename)
    ext_fmt = _EXTENSION_MAP.get(ext) if ext else None
    notes: list[str] = []

    def result(fmt: DocumentFormat, confidence: float, by: str) -> FormatDetection:
        safe = is_safe_format(fmt)
        mismatch = bool(ext_fmt is not None and ext_fmt != fmt and fmt not in (DocumentFormat.UNKNOWN, DocumentFormat.BINARY))
        if mismatch:
            notes.append(f"extension {ext} suggests {ext_fmt.value} but content is {fmt.value}")
        return FormatDetection(
            format=fmt, confidence=confidence, detected_by=by, original_byte_length=n,
            extension=ext, extension_match=(ext_fmt == fmt) if ext_fmt else False,
            declared_mime=declared_mime, mismatch=mismatch, safe=safe, notes=tuple(notes),
        )

    # empty
    if n == 0:
        return result(DocumentFormat.EMPTY, 1.0, "size")

    # executable magic / shebang
    if is_executable_content(raw):
        return result(DocumentFormat.EXECUTABLE, 0.99, "magic")
    if ext and any(ext == e for e in EXECUTABLE_EXTENSIONS_LOWER):
        notes.append(f"dangerous executable extension {ext}")
        # still classify by content below but mark unsafe via format=EXECUTABLE only if content not doc
        # choose EXECUTABLE for known exec exts
        return result(DocumentFormat.EXECUTABLE, 0.9, "extension")

    # PDF
    if raw.startswith(b"%PDF-") or raw.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"%PDF-"):
        return result(DocumentFormat.PDF, 0.99, "magic")
    # RTF
    if raw.startswith(b"{\\rtf") or raw.startswith(b"{\\RTF"):
        return result(DocumentFormat.RTF, 0.99, "magic")
    # images
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return result(DocumentFormat.PNG, 0.99, "magic")
    if raw.startswith(b"\xff\xd8\xff"):
        return result(DocumentFormat.JPEG, 0.99, "magic")
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        return result(DocumentFormat.GIF, 0.99, "magic")
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return result(DocumentFormat.WEBP, 0.99, "magic")
    if raw.startswith(b"BM"):
        return result(DocumentFormat.BMP, 0.95, "magic")
    if raw.startswith(b"II*\x00") or raw.startswith(b"MM\x00*"):
        return result(DocumentFormat.TIFF, 0.95, "magic")
    if raw.startswith(b"\x00\x00\x01\x00"):
        return result(DocumentFormat.ICO, 0.9, "magic")
    # gzip
    if raw.startswith(b"\x1f\x8b"):
        return result(DocumentFormat.GZIP, 0.99, "magic")
    # tar (ustar at 257)
    if len(raw) > 262 and raw[257:262] in (b"ustar", b"ustar\x00"):
        return result(DocumentFormat.TAR, 0.9, "magic")
    # zip family
    if raw.startswith(b"PK\x03\x04") or raw.startswith(b"PK\x05\x06") or raw.startswith(b"PK\x07\x08"):
        z = _sniff_zip(raw)
        return result(z or DocumentFormat.ZIP, 0.95, "magic+zip")

    # not a known binary magic -> try text
    if not is_probably_text(raw):
        return result(DocumentFormat.BINARY, 0.8, "heuristic")
    try:
        text = decode_text_bytes(raw)
    except UnsafeEncodingError:
        return result(DocumentFormat.BINARY, 0.7, "encoding")

    # SVG
    if _looks_like_svg(text):
        return result(DocumentFormat.SVG, 0.9, "content")
    # JSON
    if _try_json(text):
        return result(DocumentFormat.JSON, 0.9, "content")
    # HTML
    if _looks_like_html(text):
        return result(DocumentFormat.HTML, 0.85, "content")
    # XML
    if _looks_like_xml(text):
        return result(DocumentFormat.XML, 0.8, "content")
    # CSV / TSV
    if _try_delimited(text, ","):
        return result(DocumentFormat.CSV, 0.7, "content")
    if _try_delimited(text, "\t"):
        return result(DocumentFormat.TSV, 0.7, "content")
    # Markdown
    if _looks_like_markdown(text):
        return result(DocumentFormat.MARKDOWN, 0.7, "content")
    # plain text
    return result(DocumentFormat.TEXT, 0.6, "content")


EXECUTABLE_EXTENSIONS_LOWER = frozenset(
    e.lower() for e in DANGEROUS_EXTENSIONS if e.startswith(".")
) | frozenset(
    {".exe", ".dll", ".so", ".dylib", ".com", ".bat", ".cmd", ".sh", ".ps1", ".jar", ".class", ".msi", ".scr", ".vbs",
     ".py", ".rb", ".pl", ".php", ".wasm", ".bin"}
)


# ==========================================================================
# Validation
# ==========================================================================
class ValidationSeverity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    severity: ValidationSeverity = ValidationSeverity.ERROR
    field: str | None = None


@dataclass(frozen=True)
class ValidationReport:
    """Validation result with domain :class:`ValidationStatus`."""

    status: ValidationStatus
    issues: tuple[ValidationIssue, ...] = ()
    source_id: str | None = None
    original_filename: str | None = None

    @property
    def is_valid(self) -> bool:
        return self.status == ValidationStatus.VALID

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return tuple(i for i in self.issues if i.severity == ValidationSeverity.ERROR)

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        return tuple(i for i in self.issues if i.severity == ValidationSeverity.WARNING)

    @property
    def has_warnings(self) -> bool:
        return bool(self.warnings)


def validate_document(
    data: bytes,
    *,
    filename: str | None = None,
    source_id: str | None = None,
    format_detection: FormatDetection | None = None,
    max_bytes: int = MAX_DOCUMENT_BYTES,
    require_known_format: bool = True,
    require_safe_format: bool = True,
    require_source_id: bool = False,
    expected_sha256: str | None = None,
    original_preserved: bool = True,
) -> ValidationReport:
    """Validate a document; never raises on content problems, returns a report."""
    issues: list[ValidationIssue] = []

    if not isinstance(data, (bytes, bytearray, memoryview)):
        return ValidationReport(
            status=ValidationStatus.INVALID,
            issues=(ValidationIssue("NOT_BYTES", "document data must be bytes"),),
            source_id=source_id, original_filename=filename,
        )
    raw = bytes(data)

    det = format_detection or detect_format(raw, filename=filename)

    # empty
    if len(raw) == 0 or det.format == DocumentFormat.EMPTY:
        issues.append(ValidationIssue("EMPTY_DOCUMENT", "document is empty", field="data"))
    # size
    if len(raw) > max_bytes:
        issues.append(ValidationIssue("SIZE_LIMIT_EXCEEDED", f"document size {len(raw)} exceeds limit {max_bytes}", field="data"))
    # filename safety
    if filename is not None:
        if "\x00" in filename:
            issues.append(ValidationIssue("UNSAFE_FILENAME", "NUL in filename", field="filename"))
        if not is_safe_filename(filename):
            issues.append(ValidationIssue("UNSAFE_FILENAME", f"unsafe filename {filename!r}", field="filename"))
        if has_dangerous_extension(filename):
            issues.append(ValidationIssue("DANGEROUS_EXTENSION", f"dangerous extension on {filename!r}", field="filename"))
    # executable / dangerous payload
    if det.format == DocumentFormat.EXECUTABLE or is_executable_content(raw):
        issues.append(ValidationIssue("EXECUTABLE_CONTENT", "executable/script content is not a safe document", field="data"))
    dangerous = scan_for_dangerous_content(raw)
    for d in dangerous:
        issues.append(ValidationIssue("DANGEROUS_CONTENT", f"{d.kind}: {d.detail}", field="data"))
    # format
    if require_known_format and det.format in (DocumentFormat.UNKNOWN, DocumentFormat.BINARY):
        issues.append(ValidationIssue("UNKNOWN_FORMAT", f"unknown/binary format {det.format.value}", field="format"))
    if require_safe_format and not det.safe:
        issues.append(ValidationIssue("UNSAFE_FORMAT", f"format {det.format.value} is not safe to handle", field="format"))
    if det.format == DocumentFormat.EXECUTABLE:
        issues.append(ValidationIssue("UNSAFE_FORMAT", "executable format", field="format"))
    # extension/content mismatch -> warning
    if det.mismatch:
        issues.append(ValidationIssue("FORMAT_MISMATCH", "; ".join(det.notes) or "extension/content mismatch",
                                        severity=ValidationSeverity.WARNING, field="filename"))
    # encoding for text formats
    if det.format in TEXT_FORMATS:
        try:
            decode_text_bytes(raw)
        except UnsafeEncodingError as exc:
            issues.append(ValidationIssue("ENCODING_ERROR", str(exc), field="data"))
    # hash match
    if expected_sha256 is not None:
        if not verify_sha256(raw, expected_sha256):
            issues.append(ValidationIssue("HASH_MISMATCH", "content does not match expected SHA-256", field="content_hash"))
    # source id
    if require_source_id and not source_id:
        issues.append(ValidationIssue("MISSING_SOURCE_ID", "source_id is required", field="source_id"))
    # original preservation
    if not original_preserved:
        issues.append(ValidationIssue("ORIGINAL_NOT_PRESERVED", "original document is not preserved", field="original_preserved"))
    # instruction injection -> warning only (content remains data; flag for review/quarantine policy)
    if det.format in TEXT_FORMATS or det.format in (DocumentFormat.HTML, DocumentFormat.XML, DocumentFormat.SVG):
        try:
            text = decode_text_bytes(raw)
        except UnsafeEncodingError:
            text = ""
        inj = scan_for_instruction_injection(text)
        if inj:
            issues.append(ValidationIssue(
                "INSTRUCTION_INJECTION_SUSPECTED",
                f"{len(inj)} suspicious instruction-injection pattern(s); content treated as untrusted data, never followed",
                severity=ValidationSeverity.WARNING, field="data",
            ))
    # secret-like material -> warning (original preserved; redact on output)
    try:
        sample_text = decode_text_bytes(raw) if is_probably_text(raw) else ""
    except UnsafeEncodingError:
        sample_text = ""
    if sample_text and _SECRET_HINT_RE.search(sample_text):
        issues.append(ValidationIssue(
            "SECRET_LIKE_MATERIAL", "document contains secret-like material; redact on output, original preserved",
            severity=ValidationSeverity.WARNING, field="data",
        ))

    has_error = any(i.severity == ValidationSeverity.ERROR for i in issues)
    has_warning = any(i.severity == ValidationSeverity.WARNING for i in issues)
    if has_error:
        status = ValidationStatus.INVALID
    elif has_warning:
        status = ValidationStatus.NEEDS_OWNER_REVIEW
    else:
        status = ValidationStatus.VALID
    return ValidationReport(status=status, issues=tuple(issues), source_id=source_id, original_filename=filename)


_SECRET_HINT_RE = re.compile(
    r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[:=]|secret\s*[:=]|password\s*[:=]|\bAKIA[0-9A-Z]{16}\b|Bearer\s+[A-Za-z0-9_\-\.=]{8,})"
)


# ==========================================================================
# Quarantine
# ==========================================================================
class QuarantineReason(str, Enum):
    INVALID_FORMAT = "INVALID_FORMAT"
    UNKNOWN_FORMAT = "UNKNOWN_FORMAT"
    UNSAFE_FORMAT = "UNSAFE_FORMAT"
    EXECUTABLE_CONTENT = "EXECUTABLE_CONTENT"
    DANGEROUS_CONTENT = "DANGEROUS_CONTENT"
    INSTRUCTION_INJECTION_SUSPECTED = "INSTRUCTION_INJECTION_SUSPECTED"
    OVERSIZED = "OVERSIZED"
    ENCODING_ERROR = "ENCODING_ERROR"
    HASH_MISMATCH = "HASH_MISMATCH"
    EMPTY_DOCUMENT = "EMPTY_DOCUMENT"
    UNSAFE_FILENAME = "UNSAFE_FILENAME"
    PATH_TRAVERSAL = "PATH_TRAVERSAL"
    CORRUPT = "CORRUPT"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    RIGHTS_UNCLEAR = "RIGHTS_UNCLEAR"
    UNTRUSTED_SOURCE = "UNTRUSTED_SOURCE"
    DUPLICATE_CONFLICT = "DUPLICATE_CONFLICT"
    SYMLINK = "SYMLINK"
    SECRET_MATERIAL = "SECRET_MATERIAL"
    OTHER = "OTHER"


class QuarantineState(str, Enum):
    QUARANTINED = "QUARANTINED"
    RELEASED = "RELEASED"
    DISCARDED = "DISCARDED"


@dataclass(frozen=True)
class QuarantineRecord:
    quarantine_id: str
    source_id: str | None
    original_filename: str | None
    safe_filename: str | None
    sha256: str
    byte_length: int
    original_bytes: bytes
    reasons: tuple[str, ...]
    detail: str | None = None
    quarantined_at: datetime = field(default_factory=utc_now)
    state: QuarantineState = QuarantineState.QUARANTINED
    original_preserved: bool = True
    released_at: datetime | None = None
    release_approval_id: str | None = None
    actor: str = "system"

    def __post_init__(self) -> None:
        object.__setattr__(self, "quarantined_at", ensure_utc(self.quarantined_at))
        if self.released_at is not None:
            object.__setattr__(self, "released_at", ensure_utc(self.released_at))

    def verify_original_integrity(self) -> bool:
        return len(self.original_bytes) == self.byte_length and verify_sha256(self.original_bytes, self.sha256)


class QuarantineError(Exception):
    """Quarantine operation failed."""


class QuarantineStore:
    """Thread-safe in-memory quarantine. Original bytes always preserved."""

    def __init__(self) -> None:
        self._records: dict[str, QuarantineRecord] = {}
        self._lock = threading.RLock()

    def quarantine(
        self,
        data: bytes,
        *,
        source_id: str | None = None,
        original_filename: str | None = None,
        reasons: Sequence[str | QuarantineReason],
        detail: str | None = None,
        quarantine_id: str | None = None,
        quarantined_at: datetime | None = None,
        actor: str = "system",
    ) -> QuarantineRecord:
        raw = bytes(data)
        qid = quarantine_id or f"quarantine-{uuid.uuid4().hex}"
        reason_strs = tuple(r.value if isinstance(r, QuarantineReason) else str(r) for r in reasons) or (QuarantineReason.OTHER.value,)
        rec = QuarantineRecord(
            quarantine_id=qid,
            source_id=source_id,
            original_filename=original_filename,
            safe_filename=safe_filename(original_filename) if original_filename else None,
            sha256=sha256_bytes(raw),
            byte_length=len(raw),
            original_bytes=raw,
            reasons=reason_strs,
            detail=detail,
            quarantined_at=quarantined_at or utc_now(),
            state=QuarantineState.QUARANTINED,
            original_preserved=True,
            actor=actor,
        )
        with self._lock:
            self._records[qid] = rec
        return rec

    def get(self, quarantine_id: str) -> QuarantineRecord:
        with self._lock:
            try:
                return self._records[quarantine_id]
            except KeyError as exc:
                raise QuarantineError(f"unknown quarantine id {quarantine_id!r}") from exc

    def find(self, quarantine_id: str) -> QuarantineRecord | None:
        with self._lock:
            return self._records.get(quarantine_id)

    def list_quarantined(self) -> list[QuarantineRecord]:
        with self._lock:
            return [r for r in self._records.values() if r.state == QuarantineState.QUARANTINED]

    def is_quarantined(self, quarantine_id: str) -> bool:
        rec = self.find(quarantine_id)
        return rec is not None and rec.state == QuarantineState.QUARANTINED

    def release(
        self,
        quarantine_id: str,
        *,
        approval: Approval,
        now: datetime | None = None,
        actor: str | None = None,
    ) -> QuarantineRecord:
        """Release from quarantine; requires explicit approval. Never automatic."""
        rec = self.get(quarantine_id)
        if rec.state != QuarantineState.QUARANTINED:
            raise QuarantineError(f"not in QUARANTINED state: {rec.state.value}")
        if approval is None:
            raise ApprovalRequiredError("explicit approval required to release from quarantine")
        # accept action 'release_quarantine' or '*' matching target
        if not (approval.is_valid(action="release_quarantine", target_id=quarantine_id, now=now)
                or approval.is_valid(action="*", target_id=quarantine_id, now=now)):
            raise ApprovalRequiredError("valid explicit approval required to release from quarantine")
        new = replace(
            rec, state=QuarantineState.RELEASED, released_at=ensure_utc(now) if now else utc_now(),
            release_approval_id=approval.approval_id,
        )
        with self._lock:
            self._records[quarantine_id] = new
        return new

    def discard(
        self,
        quarantine_id: str,
        *,
        approval: Approval,
        now: datetime | None = None,
    ) -> QuarantineRecord:
        """Discard a quarantined doc; requires explicit approval."""
        rec = self.get(quarantine_id)
        if approval is None:
            raise ApprovalRequiredError("explicit approval required to discard quarantined document")
        if not (approval.is_valid(action="discard_quarantine", target_id=quarantine_id, now=now)
                or approval.is_valid(action="*", target_id=quarantine_id, now=now)):
            raise ApprovalRequiredError("valid explicit approval required to discard quarantined document")
        new = replace(rec, state=QuarantineState.DISCARDED)
        with self._lock:
            self._records[quarantine_id] = new
        return new


# ==========================================================================
# Duplicate detection
# ==========================================================================
class DuplicateStatus(str, Enum):
    NEW = "NEW"
    EXACT_DUPLICATE = "EXACT_DUPLICATE"
    NEAR_DUPLICATE = "NEAR_DUPLICATE"
    POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE"


class DuplicatePolicy(str, Enum):
    FLAG = "FLAG"      # import but flag duplicate
    SKIP = "SKIP"      # skip duplicates
    REJECT = "REJECT"  # reject duplicates
    ALLOW = "ALLOW"    # allow duplicates


@dataclass(frozen=True)
class DuplicateCheck:
    status: DuplicateStatus
    duplicate_of: str | None = None
    matched_on: str | None = None  # "sha256" | "normalized_text" | "token_similarity"
    similarity: float = 1.0
    checked_against_count: int = 0

    @property
    def is_duplicate(self) -> bool:
        return self.status != DuplicateStatus.NEW


def token_similarity(a: str, b: str) -> float:
    """Jaccard token similarity in [0,1] over normalised text."""
    sa = set(normalize_text_for_dedup(a).split())
    sb = set(normalize_text_for_dedup(b).split())
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / union if union else 1.0


class DuplicateDetector:
    """Detect exact (SHA-256) and near (normalised-text/token) duplicates."""

    def __init__(self, *, similarity_threshold: float = 0.95) -> None:
        self.similarity_threshold = similarity_threshold
        self._by_sha256: dict[str, str] = {}
        self._by_normalized: dict[str, str] = {}
        self._normalized_items: list[tuple[str, str]] = []  # (normalized, id)
        self._lock = threading.RLock()

    def check(
        self,
        *,
        sha256: str | None = None,
        text: str | None = None,
        original_text: str | None = None,
        data: bytes | None = None,
        document_id: str | None = None,
    ) -> DuplicateCheck:
        """Check without registering."""
        sha = sha256 or (sha256_bytes(data) if data is not None else None)
        body = text if text is not None else original_text
        norm = normalize_text_for_dedup(body) if body else None
        with self._lock:
            count = len(self._by_sha256)
            # exact byte hash match
            if sha and sha in self._by_sha256:
                return DuplicateCheck(DuplicateStatus.EXACT_DUPLICATE, self._by_sha256[sha], "sha256", 1.0, count)
            # exact normalized-text match
            if norm and norm in self._by_normalized:
                return DuplicateCheck(DuplicateStatus.NEAR_DUPLICATE, self._by_normalized[norm], "normalized_text", 1.0, count)
            # token similarity
            if norm:
                best_id = None
                best_sim = 0.0
                for other_norm, other_id in self._normalized_items:
                    sim = token_similarity(norm, other_norm)
                    if sim > best_sim:
                        best_sim, best_id = sim, other_id
                if best_id is not None and best_sim >= self.similarity_threshold:
                    return DuplicateCheck(DuplicateStatus.NEAR_DUPLICATE, best_id, "token_similarity", best_sim, count)
                if best_id is not None and best_sim >= 0.5:
                    return DuplicateCheck(DuplicateStatus.POSSIBLE_DUPLICATE, best_id, "token_similarity", best_sim, count)
        return DuplicateCheck(DuplicateStatus.NEW, None, None, 0.0, count)

    def register(
        self,
        *,
        sha256: str | None = None,
        text: str | None = None,
        original_text: str | None = None,
        data: bytes | None = None,
        document_id: str | None = None,
    ) -> None:
        sha = sha256 or (sha256_bytes(data) if data is not None else None)
        body = text if text is not None else original_text
        norm = normalize_text_for_dedup(body) if body else None
        doc_id = document_id or sha or f"doc-{uuid.uuid4().hex}"
        with self._lock:
            if sha:
                self._by_sha256.setdefault(sha, doc_id)
            if norm:
                self._by_normalized.setdefault(norm, doc_id)
                self._normalized_items.append((norm, doc_id))

    def find_duplicates(self, sha256: str) -> list[str]:
        with self._lock:
            return [sha256] if sha256 in self._by_sha256 else []


# ==========================================================================
# Import preview / result
# ==========================================================================
class ImportStatus(str, Enum):
    PREVIEW = "PREVIEW"
    DRY_RUN = "DRY_RUN"
    WOULD_IMPORT = "WOULD_IMPORT"
    WOULD_QUARANTINE = "WOULD_QUARANTINE"
    WOULD_BLOCK_RIGHTS = "WOULD_BLOCK_RIGHTS"
    WOULD_REQUIRE_APPROVAL = "WOULD_REQUIRE_APPROVAL"
    WOULD_SKIP_DUPLICATE = "WOULD_SKIP_DUPLICATE"
    WOULD_REJECT = "WOULD_REJECT"
    IMPORTED = "IMPORTED"
    QUARANTINED = "QUARANTINED"
    BLOCKED_RIGHTS = "BLOCKED_RIGHTS"
    NEEDS_APPROVAL = "NEEDS_APPROVAL"
    REJECTED = "REJECTED"
    SKIPPED_DUPLICATE = "SKIPPED_DUPLICATE"


@dataclass(frozen=True)
class ImportPreview:
    """Non-mutating preview of an import. Always safe to compute."""

    source_id: str
    approval_target: str
    acquired_at: datetime
    original_filename: str | None
    safe_filename: str | None
    byte_length: int
    sha256: str
    format: FormatDetection
    safe_format: bool
    sanitized_text: str | None
    original_artifact: OriginalArtifact
    validation: ValidationReport
    rights: RightsDecision
    duplicate: DuplicateCheck
    dangerous_findings: tuple[DangerousFinding, ...] = ()
    injection_findings: tuple[InjectionFinding, ...] = ()
    quarantine_reasons: tuple[str, ...] = ()
    would_import: bool = False
    would_quarantine: bool = False
    would_block_rights: bool = False
    would_require_approval: bool = False
    approval_satisfied: bool = False
    would_skip_duplicate: bool = False
    duplicate_policy: DuplicatePolicy = DuplicatePolicy.FLAG
    explicit_approval_required: bool = True
    dry_run: bool = True
    planned_actions: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    source_reference: str | None = None
    original_source_reference: str | None = None
    source_version: str | None = None
    actor: str = "system"
    source_type: SourceType = SourceType.UNKNOWN_PROVENANCE

    def __post_init__(self) -> None:
        object.__setattr__(self, "acquired_at", ensure_utc(self.acquired_at))

    @property
    def requires_approval(self) -> bool:
        return self.would_require_approval or self.explicit_approval_required

    @property
    def would_block(self) -> bool:
        return self.would_quarantine or self.would_block_rights

    @property
    def is_duplicate(self) -> bool:
        return self.duplicate.is_duplicate


@dataclass(frozen=True)
class ImportResult:
    status: ImportStatus
    preview: ImportPreview
    committed: bool = False
    dry_run: bool = False
    evidence: EvidenceProvenance | None = None
    original_artifact: OriginalArtifact | None = None
    quarantine_record: QuarantineRecord | None = None
    approval_id: str | None = None
    notes: tuple[str, ...] = ()

    @property
    def imported(self) -> bool:
        return self.committed and self.status == ImportStatus.IMPORTED


# module-level convenience
def preview_import(service: "IngestionService", **kwargs) -> ImportPreview:
    return service.preview_import(**kwargs)


# ==========================================================================
# Errors
# ==========================================================================
class IngestionError(Exception):
    """Base error for ingestion."""


class RightsDeniedError(IngestionError):
    """Rights gate denied the action."""


class ValidationFailedError(IngestionError):
    """Document failed validation."""


# NOTE: `QuarantineError` above intentionally subclasses Exception independently.


# ==========================================================================
# Ingestion service
# ==========================================================================
DEFAULT_APPROVAL_ACTION = "import"


class IngestionService:
    """Safe ingestion pipeline bound to a :class:`SourceRegistry`."""

    def __init__(
        self,
        registry: SourceRegistry | None = None,
        *,
        quarantine: QuarantineStore | None = None,
        duplicates: DuplicateDetector | None = None,
        max_document_bytes: int = MAX_DOCUMENT_BYTES,
        allowed_formats: Iterable[DocumentFormat] | None = None,
        require_rights_gate: bool = True,
        rights_purpose: str = "import",
        require_explicit_approval: bool = True,
        duplicate_policy: DuplicatePolicy = DuplicatePolicy.FLAG,
        synthetic_only: bool = False,
    ) -> None:
        self.registry = registry or SourceRegistry()
        self.quarantine = quarantine or QuarantineStore()
        self.duplicates = duplicates or DuplicateDetector()
        self.max_document_bytes = max_document_bytes
        self.allowed_formats = frozenset(allowed_formats) if allowed_formats is not None else None
        self.require_rights_gate = require_rights_gate
        self.rights_purpose = rights_purpose
        self.require_explicit_approval = require_explicit_approval
        self.duplicate_policy = duplicate_policy
        self.synthetic_only = synthetic_only

    # -- source resolution ------------------------------------------------
    def _resolve_source(
        self, *, source_id: str, source: SourceDocument | None, rights_status: RightsStatus | None,
    ) -> SourceDocument:
        if source is not None:
            return source
        if source_id in self.registry:
            return self.registry.get(source_id)
        # no registered source: construct ephemeral synthetic source with explicit rights (default UNKNOWN -> blocked)
        from .domain import LegalDate, LegalInterval
        return SourceDocument(
            source_id=source_id,
            source_name=f"UNREGISTERED {source_id}",
            source_owner="UNKNOWN",
            source_url_or_location=f"unregistered://{source_id}",
            source_type=SourceType.UNKNOWN_PROVENANCE,
            jurisdiction_id="UNKNOWN",
            coverage_period=LegalInterval(start=LegalDate.not_applicable()),
            license_or_rights_status=rights_status or RightsStatus.RIGHTS_UNKNOWN,
        )

    # -- preview (no side effects) ---------------------------------------
    def preview_import(
        self,
        *,
        source_id: str,
        data: bytes,
        filename: str | None = None,
        source: SourceDocument | None = None,
        rights_status: RightsStatus | None = None,
        approval: Approval | None = None,
        acquired_at: datetime | None = None,
        source_version: str | None = None,
        source_reference: str | None = None,
        original_source_reference: str | None = None,
        page_or_article_location: str | None = None,
        actor: str = "system",
        duplicate_policy: DuplicatePolicy | None = None,
        max_bytes: int | None = None,
        now: datetime | None = None,
    ) -> ImportPreview:
        """Compute a non-mutating :class:`ImportPreview`. No side effects."""
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise UnsafeDocumentError("data must be bytes")
        raw = bytes(data)
        limit = self.max_document_bytes if max_bytes is None else max_bytes
        current = ensure_utc(now) if now is not None else (ensure_utc(acquired_at) if acquired_at is not None else utc_now())
        policy = duplicate_policy or self.duplicate_policy

        notes: list[str] = []
        quarantine_reasons: list[str] = []

        # safe filename
        safe_name = safe_filename(filename) if filename else None
        if filename is not None and not is_safe_filename(filename):
            quarantine_reasons.append(QuarantineReason.UNSAFE_FILENAME.value)
            notes.append(f"unsafe filename {filename!r} sanitised to {safe_name!r}")

        # size
        oversized = len(raw) > limit
        if oversized:
            quarantine_reasons.append(QuarantineReason.OVERSIZED.value)

        # executable / dangerous
        dangerous: list[DangerousFinding] = list(scan_for_dangerous_content(raw))
        if is_executable_content(raw):
            quarantine_reasons.append(QuarantineReason.EXECUTABLE_CONTENT.value)
        if any(d.kind not in ("EXECUTABLE_MAGIC", "SHEBANG_SCRIPT") for d in dangerous):
            quarantine_reasons.append(QuarantineReason.DANGEROUS_CONTENT.value)
        if any(d.kind in ("EXECUTABLE_MAGIC", "SHEBANG_SCRIPT") for d in dangerous):
            quarantine_reasons.append(QuarantineReason.EXECUTABLE_CONTENT.value)
        if filename and has_dangerous_extension(filename):
            quarantine_reasons.append(QuarantineReason.EXECUTABLE_CONTENT.value)

        # format detection
        det = detect_format(raw, filename=filename)
        safe_format = det.safe and not oversized and not dangerous
        if self.allowed_formats is not None and det.format not in self.allowed_formats:
            safe_format = False
            notes.append(f"format {det.format.value} not in allowed_formats")
        if det.format == DocumentFormat.UNKNOWN:
            quarantine_reasons.append(QuarantineReason.UNKNOWN_FORMAT.value)
        if det.format == DocumentFormat.BINARY:
            quarantine_reasons.append(QuarantineReason.UNSAFE_FORMAT.value)
        if det.format == DocumentFormat.EXECUTABLE:
            quarantine_reasons.append(QuarantineReason.EXECUTABLE_CONTENT.value)
        if det.format == DocumentFormat.EMPTY:
            quarantine_reasons.append(QuarantineReason.EMPTY_DOCUMENT.value)
        if not det.safe:
            quarantine_reasons.append(QuarantineReason.UNSAFE_FORMAT.value)

        # original preservation (original bytes unchanged)
        original = OriginalArtifact.capture(raw, original_filename=filename)

        # sanitized derived text
        sanitized: str | None = None
        if det.format in TEXT_FORMATS:
            try:
                sanitized = sanitize_text(decode_text_bytes(raw))
            except UnsafeEncodingError:
                quarantine_reasons.append(QuarantineReason.ENCODING_ERROR.value)
        elif det.format in (DocumentFormat.HTML, DocumentFormat.XML, DocumentFormat.SVG):
            try:
                sanitized = sanitize_text(decode_text_bytes(raw))
            except UnsafeEncodingError:
                sanitized = None

        # instruction injection (flag; content remains data)
        injection: list[InjectionFinding] = []
        if sanitized:
            injection = scan_for_instruction_injection(sanitized)

        # validation
        validation = validate_document(
            raw, filename=filename, source_id=source_id, format_detection=det,
            max_bytes=limit, original_preserved=True,
        )
        if not validation.is_valid and validation.status == ValidationStatus.INVALID:
            quarantine_reasons.append(QuarantineReason.VALIDATION_FAILED.value)

        # rights gate
        src = self._resolve_source(source_id=source_id, source=source, rights_status=rights_status)
        synthetic_block = self.synthetic_only and src.source_type != SourceType.SYNTHETIC
        if synthetic_block:
            notes.append("synthetic_only=True but source is not SYNTHETIC; blocked")
            quarantine_reasons.append("UNTRUSTED_SOURCE")
        rights = check_rights(
            src, purpose=self.rights_purpose, approval=approval, now=current,
            jurisdiction=src.jurisdiction_id, as_of=current.date(),
            grants=tuple(self.registry._rights_grants.get(src.source_id, ())),
            reviews=tuple(self.registry._rights_reviews.get(src.source_id, ())),
        )
        would_block_rights = False
        if self.require_rights_gate and not rights.can_proceed:
            would_block_rights = True
        # explicit approval satisfaction for rights
        approval_satisfied_rights = rights.approval_satisfied

        # duplicate detection (check only; no registration)
        dup = self.duplicates.check(sha256=sha256_bytes(raw), text=sanitized, document_id=source_id)
        would_skip_duplicate = dup.is_duplicate and policy in (DuplicatePolicy.SKIP, DuplicatePolicy.REJECT)
        if dup.status == DuplicateStatus.EXACT_DUPLICATE:
            notes.append(f"exact duplicate of {dup.duplicate_of} (sha256 match)")

        # explicit approval for commit
        approval_satisfied = bool(
            approval is not None and approval.is_valid(action=DEFAULT_APPROVAL_ACTION, target_id=source_id, now=current)
        )

        would_quarantine = bool(quarantine_reasons) or validation.status == ValidationStatus.INVALID or not safe_format or synthetic_block
        # de-dup reasons preserving order
        seen: set[str] = set()
        qreasons: list[str] = []
        for r in quarantine_reasons:
            if r not in seen:
                seen.add(r)
                qreasons.append(r)

        would_block_rights = bool(would_block_rights)
        would_import = (
            not would_quarantine
            and not would_block_rights
            and not would_skip_duplicate
            and validation.status != ValidationStatus.INVALID
            and safe_format
        )

        planned: list[str] = []
        if would_quarantine:
            planned.append("QUARANTINE")
        elif would_block_rights:
            planned.append("BLOCK_RIGHTS")
        else:
            planned.append("IMPORT" if would_import else "REVIEW")
        if would_skip_duplicate:
            planned.append("SKIP_DUPLICATE")
        if rights.approval_required:
            planned.append("REQUIRE_OWNER_APPROVAL")
        planned.append("PRESERVE_ORIGINAL")
        planned.append("RECORD_PROVENANCE")

        return ImportPreview(
            source_id=source_id,
            approval_target=source_id,
            acquired_at=current,
            original_filename=filename,
            safe_filename=safe_name,
            byte_length=len(raw),
            sha256=sha256_bytes(raw),
            format=det,
            safe_format=safe_format,
            sanitized_text=sanitized,
            original_artifact=original,
            validation=validation,
            rights=rights,
            duplicate=dup,
            dangerous_findings=tuple(dangerous),
            injection_findings=tuple(injection),
            quarantine_reasons=tuple(qreasons),
            would_import=would_import,
            would_quarantine=would_quarantine,
            would_block_rights=would_block_rights,
            would_require_approval=rights.approval_required or rights.decision == RightsGateDecision.REQUIRE_APPROVAL,
            approval_satisfied=approval_satisfied or approval_satisfied_rights,
            would_skip_duplicate=would_skip_duplicate,
            duplicate_policy=policy,
            explicit_approval_required=self.require_explicit_approval,
            dry_run=True,
            planned_actions=tuple(planned),
            notes=tuple(notes),
            source_reference=source_reference or filename or source_id,
            original_source_reference=original_source_reference or filename or source_reference or source_id,
            source_version=source_version,
            actor=actor,
            source_type=src.source_type,
        )

    # dry-run alias
    def dry_run(self, **kwargs) -> ImportResult:
        """Dry-run: compute preview; mutate nothing; no approval required."""
        preview = self.preview_import(**kwargs)
        if preview.would_quarantine:
            status = ImportStatus.WOULD_QUARANTINE
        elif preview.would_block_rights:
            status = ImportStatus.WOULD_BLOCK_RIGHTS
        elif preview.would_require_approval:
            status = ImportStatus.WOULD_REQUIRE_APPROVAL
        elif preview.would_skip_duplicate:
            status = ImportStatus.WOULD_SKIP_DUPLICATE
        elif preview.would_import:
            status = ImportStatus.WOULD_IMPORT
        else:
            status = ImportStatus.WOULD_REJECT
        return ImportResult(status=status, preview=preview, committed=False, dry_run=True,
                            original_artifact=preview.original_artifact)

    # -- commit (explicit approval; applies side effects) -----------------
    def commit_import(
        self,
        preview: ImportPreview,
        *,
        approval: Approval | None = None,
        require_explicit_approval: bool | None = None,
        duplicate_policy: DuplicatePolicy | None = None,
        actor: str | None = None,
        now: datetime | None = None,
    ) -> ImportResult:
        """Apply a preview. Requires explicit approval; never infers it."""
        require_approval = self.require_explicit_approval if require_explicit_approval is None else require_explicit_approval
        policy = duplicate_policy or preview.duplicate_policy
        current = ensure_utc(now) if now is not None else utc_now()
        who = actor or preview.actor

        # 1) rights gate cannot be bypassed; re-check scoped rights at commit.
        # F4/F5: do NOT trust a caller-constructed ImportPreview; re-derive
        # `src` from the registry; key everything on `src.source_id`;
        # re-apply `approval`; `synthetic_only` on registry source type.
        if preview.would_block_rights:
            return ImportResult(status=ImportStatus.BLOCKED_RIGHTS, preview=preview, committed=False,
                                notes=("rights gate denied",) + preview.rights.reasons)
        src = None
        if preview.source_id in self.registry:
            src = self.registry.get(preview.source_id)
        else:
            src = self._resolve_source(source_id=preview.source_id, source=None, rights_status=None)
        if self.require_rights_gate:
            recheck = check_rights(
                src, purpose=self.rights_purpose, approval=approval, now=current,
                jurisdiction=src.jurisdiction_id, as_of=current.date(),
                grants=tuple(self.registry._rights_grants.get(src.source_id, ())),
                reviews=tuple(self.registry._rights_reviews.get(src.source_id, ())),
            )
            if not recheck.can_proceed:
                return ImportResult(status=ImportStatus.BLOCKED_RIGHTS, preview=preview, committed=False,
                                    notes=("scoped rights re-check denied at commit",) + recheck.reasons)
        # F4: `preview` is not trusted; re-derive registry source + verify
        # original artifact integrity + source id consistency.
        if src.source_id != preview.source_id:
            return ImportResult(status=ImportStatus.BLOCKED_RIGHTS, preview=preview, committed=False,
                                notes=("preview source_id does not match resolved source",))
        if self.synthetic_only and src.source_type != SourceType.SYNTHETIC:
            return ImportResult(status=ImportStatus.QUARANTINED, preview=preview, committed=False,
                                notes=("synthetic_only=True but source is not SYNTHETIC; blocked",))
        try:
            if not preview.original_artifact.verify_integrity():
                return ImportResult(status=ImportStatus.REJECTED, preview=preview, committed=False,
                                    notes=("original artifact integrity check failed",))
        except Exception:
            return ImportResult(status=ImportStatus.REJECTED, preview=preview, committed=False,
                                notes=("original artifact integrity check failed",))

        # 2) explicit approval
        approval_id: str | None = None
        if require_approval:
            if approval is None:
                raise ApprovalRequiredError(
                    f"explicit approval required to import target {preview.approval_target!r}"
                )
            if not approval.is_valid(action=DEFAULT_APPROVAL_ACTION, target_id=src.source_id, now=current):
                raise ApprovalRequiredError(
                    f"invalid/insufficient explicit approval for action='import' target={src.source_id!r}"
                )
            approval_id = approval.approval_id

        # B1: synthetic-only cannot be bypassed; re-check source type.
        if self.synthetic_only and preview.source_type != SourceType.SYNTHETIC:
            return ImportResult(status=ImportStatus.QUARANTINED, preview=preview, committed=False,
                                notes=("synthetic_only=True but source is not SYNTHETIC; blocked",))

        # 3) quarantine suspicious/invalid docs (not imported); no release without separate approval.
        # F4/TASK 003-A: `preview` is NOT trusted; recompute quarantine server-side
        # from the preserved original bytes; verify sha256/byte_length match the artifact.
        _orig = preview.original_artifact
        _orig_bytes = _orig.original_bytes
        _orig_name = _orig.original_filename
        # verify caller did not forge sha256/byte_length vs the preserved artifact
        if preview.sha256 != _orig.sha256 or preview.byte_length != len(_orig_bytes):
            return ImportResult(status=ImportStatus.REJECTED, preview=preview, committed=False, approval_id=approval_id,
                                original_artifact=_orig, notes=("preview sha256/byte_length does not match preserved original",))
        # recompute quarantine predicate from preserved original bytes
        _re_det = detect_format(_orig_bytes, filename=_orig_name)
        _re_dangerous = scan_for_dangerous_content(_orig_bytes)
        _re_safe_format = _re_det.safe and not _re_dangerous and not is_executable_content(_orig_bytes)
        if _orig_name is not None and (not is_safe_filename(_orig_name) or has_dangerous_extension(_orig_name)):
            _re_safe_format = False
        # re-apply service format policy server-side; caller `safe_format`/`would_quarantine` not trusted
        if self.allowed_formats is not None and _re_det.format not in self.allowed_formats:
            _re_safe_format = False
        _re_validation = validate_document(
            _orig_bytes, filename=_orig_name, source_id=src.source_id, format_detection=_re_det,
            max_bytes=self.max_document_bytes, original_preserved=True,
        )
        _re_quarantine_reasons = (
            ([QuarantineReason.EXECUTABLE_CONTENT.value] if is_executable_content(_orig_bytes) else [])
            + ([QuarantineReason.DANGEROUS_CONTENT.value] if _re_dangerous else [])
            + ([QuarantineReason.VALIDATION_FAILED.value] if _re_validation.status == ValidationStatus.INVALID else [])
            + ([] if _re_safe_format else [QuarantineReason.UNSAFE_FORMAT.value])
            + ([QuarantineReason.UNSAFE_FILENAME.value] if (_orig_name is not None and not is_safe_filename(_orig_name)) else [])
        )
        # server-derived; caller `would_quarantine` only fail-closed OR (caller False never clears)
        _server_would_quarantine = (
            not _re_safe_format
            or _re_validation.status == ValidationStatus.INVALID
            or bool(_re_dangerous)
            or is_executable_content(_orig_bytes)
            or bool(preview.would_quarantine)
        )
        if _server_would_quarantine:
            rec = self.quarantine.quarantine(
                preview.original_artifact.copy_bytes(),
                source_id=preview.source_id,
                original_filename=preview.original_filename,
                reasons=tuple(dict.fromkeys(_re_quarantine_reasons)) or (QuarantineReason.VALIDATION_FAILED.value,),
                detail="; ".join(dict.fromkeys(_re_quarantine_reasons)),
                quarantined_at=current,
                actor=who,
            )
            return ImportResult(status=ImportStatus.QUARANTINED, preview=preview, committed=False,
                                quarantine_record=rec, approval_id=approval_id, original_artifact=preview.original_artifact,
                                notes=("document quarantined; not imported",))

        # 4) duplicate policy
        if preview.duplicate.is_duplicate and policy == DuplicatePolicy.REJECT:
            return ImportResult(status=ImportStatus.REJECTED, preview=preview, committed=False, approval_id=approval_id,
                                notes=(f"duplicate rejected: {preview.duplicate.duplicate_of}",))
        if preview.duplicate.is_duplicate and policy == DuplicatePolicy.SKIP:
            return ImportResult(status=ImportStatus.SKIPPED_DUPLICATE, preview=preview, committed=False, approval_id=approval_id,
                                notes=(f"duplicate skipped: {preview.duplicate.duplicate_of}",))

        # 5) build provenance + preserve original + register duplicate
        artifact = preview.original_artifact
        chain = ProvenanceChain().record(
            ProvenanceAction.RECEIVED, actor=who, occurred_at=preview.acquired_at,
            details={"source_id": preview.source_id, "filename": preview.original_filename or ""},
            output_sha256=preview.sha256,
        ).record(
            ProvenanceAction.ORIGINAL_PRESERVED, actor=who, occurred_at=current,
            details={"byte_length": str(artifact.byte_length)}, output_sha256=artifact.sha256,
        ).record(
            ProvenanceAction.HASHED, actor=who, occurred_at=current, details={"algorithm": "sha256"}, output_sha256=preview.sha256,
        ).record(
            ProvenanceAction.FORMAT_DETECTED, actor=who, occurred_at=current, details={"format": preview.format.format.value},
        ).record(
            ProvenanceAction.VALIDATED, actor=who, occurred_at=current, details={"status": preview.validation.status.value},
        ).record(
            ProvenanceAction.RIGHTS_CHECKED, actor=who, occurred_at=current,
            details={"decision": preview.rights.decision.value, "rights": preview.rights.rights_status.value},
        ).record(
            ProvenanceAction.DUPLICATE_CHECKED, actor=who, occurred_at=current, details={"status": preview.duplicate.status.value},
        )
        if approval_id:
            chain = chain.record(ProvenanceAction.APPROVED, actor=who, occurred_at=current, approval_id=approval_id,
                                 details={"action": DEFAULT_APPROVAL_ACTION})
        chain = chain.record(ProvenanceAction.IMPORTED, actor=who, occurred_at=current, output_sha256=preview.sha256)

        evidence = build_evidence_provenance(
            source_id=preview.source_id,
            source_reference=preview.source_reference or preview.original_filename or preview.source_id,
            original_source_reference=preview.original_source_reference or preview.source_reference or preview.source_id,
            document_hash=preview.sha256,
            acquisition_timestamp=preview.acquired_at,
            page_or_article_location=None,
            extracted_text_reference=None,
            source_version=preview.source_version,
            original_filename=preview.original_filename,
            original_byte_length=artifact.byte_length,
            original_preserved=True,
            original_artifact=artifact,
            extraction_method="safe-extract" if preview.sanitized_text is not None else None,
            chain=chain,
        )

        self.duplicates.register(
            sha256=preview.sha256,
            text=preview.sanitized_text,
            document_id=evidence.evidence_id,
        )

        return ImportResult(
            status=ImportStatus.IMPORTED, preview=preview, committed=True, dry_run=False,
            evidence=evidence, original_artifact=artifact, approval_id=approval_id,
        )

    # -- convenience ------------------------------------------------------
    def import_document(
        self,
        *,
        source_id: str,
        data: bytes,
        filename: str | None = None,
        dry_run: bool = False,
        approval: Approval | None = None,
        require_explicit_approval: bool | None = None,
        duplicate_policy: DuplicatePolicy | None = None,
        actor: str = "system",
        **kwargs,
    ) -> ImportResult:
        """Preview + (optionally) commit. ``dry_run=True`` mutates nothing."""
        preview_kwargs = dict(source_id=source_id, data=data, filename=filename, actor=actor,
                              duplicate_policy=duplicate_policy, **kwargs)
        preview = self.preview_import(approval=approval, **preview_kwargs)
        if dry_run:
            return self._dry_run_result(preview)
        return self.commit_import(preview, approval=approval, require_explicit_approval=require_explicit_approval,
                                  duplicate_policy=duplicate_policy, actor=actor)

    def _dry_run_result(self, preview: ImportPreview) -> ImportResult:
        if preview.would_quarantine:
            status = ImportStatus.WOULD_QUARANTINE
        elif preview.would_block_rights:
            status = ImportStatus.WOULD_BLOCK_RIGHTS
        elif preview.would_require_approval:
            status = ImportStatus.WOULD_REQUIRE_APPROVAL
        elif preview.would_skip_duplicate:
            status = ImportStatus.WOULD_SKIP_DUPLICATE
        elif preview.would_import:
            status = ImportStatus.WOULD_IMPORT
        else:
            status = ImportStatus.WOULD_REJECT
        return ImportResult(status=status, preview=preview, committed=False, dry_run=True,
                            original_artifact=preview.original_artifact)
