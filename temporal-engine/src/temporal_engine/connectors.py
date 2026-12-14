"""Replaceable source connector and file intake interfaces. No scraping."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Protocol

from .evidence import sha256_bytes
from .ingestion import DocumentFormat, detect_format
from .security import safe_read_bytes


@dataclass(frozen=True)
class SourceDocumentRef:
    source_id: str
    locator: str
    name: str
    size_bytes: int | None = None
    media_type: str | None = None


@dataclass(frozen=True)
class FetchedDocument:
    ref: SourceDocumentRef
    data: bytes
    original_filename: str | None
    original_preserved: bool = True

    def __post_init__(self) -> None:
        if not self.original_preserved:
            raise ValueError("original source document must be preserved")


class SourceConnector(Protocol):
    source_id: str

    def list_documents(self) -> Iterable[SourceDocumentRef]: ...
    def fetch(self, ref: SourceDocumentRef) -> FetchedDocument: ...


class TextExtractor(Protocol):
    def extract_text(self, document: FetchedDocument) -> str | None: ...


class SanitizedTextExtractor:
    """Safe derived-text extractor. Original bytes remain unchanged."""

    def extract_text(self, document: FetchedDocument) -> str | None:
        # No OCR/PDF parser is bundled; binary formats return None, not invented text.
        if document.data.startswith((b"%PDF", b"PK\x03\x04")):
            return None
        try:
            from .security import UnsafeEncodingError, decode_text_bytes, sanitize_text
            return sanitize_text(decode_text_bytes(document.data))
        except UnsafeEncodingError:
            return None


class Normalizer(Protocol):
    def normalize(self, text: str) -> str: ...


class ConservativeNormalizer:
    """Normalization for matching only; original text is never overwritten."""

    def normalize(self, text: str) -> str:
        return " ".join(text.split())


class FileConnector:
    """File intake connector. Reads bytes read-only; no execution."""

    def __init__(self, root: Path, source_id: str = "synthetic-file-source") -> None:
        self.root = root.resolve()
        self.source_id = source_id

    def list_documents(self) -> tuple[SourceDocumentRef, ...]:
        refs: list[SourceDocumentRef] = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            # B10: never follow symlinks; keep the lexical name (no resolve()).
            if path.is_symlink():
                continue
            resolved = path.resolve()
            try:
                resolved.relative_to(self.root)
            except ValueError:
                continue
            stat = resolved.stat()
            refs.append(SourceDocumentRef(source_id=self.source_id, locator=str(resolved.relative_to(self.root)), name=resolved.name, size_bytes=stat.st_size))
        return tuple(refs)

    def fetch(self, ref: SourceDocumentRef) -> FetchedDocument:
        # B10: don't resolve() away symlink evidence; `safe_read_bytes`
        # (allow_symlinks=False) rejects symlinks + enforces containment/size.
        target = self.root / ref.locator
        data = safe_read_bytes(str(target), base_dir=str(self.root), allow_symlinks=False)
        return FetchedDocument(ref=ref, data=data, original_filename=ref.name)

    def detect(self, document: FetchedDocument) -> DocumentFormat:
        return detect_format(document.data, document.original_filename)

    def sha256(self, document: FetchedDocument) -> str:
        return sha256_bytes(document.data)
