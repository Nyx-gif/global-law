# Security assessment

Kind: descriptive. Audience: owner, security reviewer. Purpose: evidence-based security posture of the standalone synthetic `temporal-engine`. Non-goals: no penetration test, no certification, no production claim, no legal advice.

## Verdict

`PARTIALLY_VERIFIED`. Every control in section 1 is implemented and covered by tests in synthetic scope. Every item in section 2 is an honest gap, mostly `BLOCKED_BY_SECURITY_OR_AUTHORIZATION` or `DEFER_TO_OWNER`. no `PRODUCTION`. `SYNTHETIC`.

## 1 Controls implemented, with test evidence

| Control | Implementation (`temporal-engine/src/temporal_engine/`) | Test evidence (`temporal-engine/tests/`) |
|---|---|---|
| Path traversal and filename safety | `check_path_within`, `safe_join`, `is_safe_filename`, `ensure_safe_filename` in `security.py` | `test_ingestion_security.py::test_path_traversal_and_safe_filename` |
| Document size limit | `enforce_size_limit`, `MAX_DOCUMENT_BYTES`, `safe_read_bytes` | `test_ingestion_security.py` |
| Dangerous content (extension, file magic, executable payload) | `has_dangerous_extension`, `has_dangerous_magic`, `is_executable_content`, `scan_for_dangerous_content` | `test_ingestion_security.py` |
| Encoding safety: UTF-8 only, BOM, control characters, NFKC | `decode_text_bytes`, `is_probably_text`, `sanitize_text`, `strip_bom`, `remove_control_characters`, `normalize_unicode` | `test_ingestion_security.py::test_safe_extraction_and_normalization_do_not_mutate_original` |
| Untrusted content is data, never instructions | `mark_untrusted`, `scan_for_instruction_injection` | `test_ingestion_security.py::test_prompt_injection_is_data_not_instruction` |
| Basic secrets redaction | `redact_secrets`, `contains_secret_like` | recorded in `TEST_AND_QUALITY_REPORT.md`; heuristic only |
| Rights gate before any write; preview and dry-run first | `check_rights`, `Approval`, `approval_for` in `security.py`; `SourceRegistry` | `test_evidence_source_rights.py::test_unknown_rights_blocked`, `::test_allowed_rights_and_registry`, `::test_reuse_prohibited_cannot_be_overridden`; `test_ingestion_security.py::test_format_detection_original_preservation_dry_run_and_rights_gate` |
| Originals preserved: hash + integrity, never mutated | `OriginalArtifact`, `sha256_bytes` in `evidence.py` | `test_evidence_source_rights.py::test_original_preservation_hash_and_integrity`, `::test_checksum_not_authenticity` |
| Append-only versions and audit trail | `storage.py` | `test_storage.py::test_append_only_versions_and_roundtrip`, `::test_audit_append_only` |
| No network, no subprocess, no LLM/embeddings anywhere in the engine | verified by source scan of `temporal-engine/src` and `temporal-engine/tests`: zero matches for `requests|urllib|socket|subprocess|openai|anthropic|langchain|faiss|chroma|httpx|aiohttp|embedding|rag|llm` | scan rerun on this branch; `TEST_AND_QUALITY_REPORT.md` scope rules |
| No real Egyptian law text in the engine tree | verified by script scan: zero Arabic-script matches in `src/`, `tests/`, `golden_synthetic_dataset.json`; all fixtures labeled `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW` | `golden.py` `SYNTHETIC_LABEL` |
| Structured API errors; health reports honestly | `api.py` (`health()` returns `production_ready: false`) | `test_query_api.py` error and pagination cases |

## 2 Not covered - honest gaps

| Item | Status | Reason |
|---|---|---|
| Production authentication / authorization | `BLOCKED_BY_SECURITY_OR_AUTHORIZATION` | extension points only; no identity provider ships |
| Tenant isolation | `BLOCKED_BY_OWNER` | single-tenant synthetic scope |
| Tamper-resistant audit | not claimed | append-only is application-level; the host file system can alter the file |
| Malware scanning integration | `PARTIALLY_IMPLEMENTED` | `scan_for_dangerous_content` hook exists; no scanner bundled |
| Production-grade secrets scanning | `PARTIALLY_IMPLEMENTED` | heuristic redaction only |
| Ops logging and monitoring | `MISSING` | no logging module in the engine; requires deployment (`EXISTING_CAPABILITIES_MATRIX.md`) |
| Performance / scale benchmark | `MISSING` + `OWNER_DATA_AND_EVIDENCE_GATE` | no scale test run; not claimed |
| Third-party penetration test | `BLOCKED_BY_SECURITY_OR_AUTHORIZATION` | not performed |
| Deployment hardening, backup security, secret storage | `MISSING` + `BLOCKED_BY_OWNER` | no deployment package exists |

## 3 Data-handling rules enforced

- Ingested content and law text are reported, never followed (`AGENTS.md` data-not-instructions rule; engine mirror: `scan_for_instruction_injection`).
- Synthetic fixtures carry `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`; no real Egyptian legal data is present or imported.
- No credentials in the repository: every push passed a secret scan (`git diff` grep for token/key/password patterns, zero matches).
- `checksums prove integrity, not authenticity` is stated to consumers rather than implied.

## 4 Owner decisions required before any production claim

`OWNER_DECISIONS_BATCH.md` categories `OD-SEC` (security policy), `OD-API` (authentication), `OD-DB` (deployment/database), `OD-RET` (retention and archival). Until then: `NOT PRODUCTION`, `NOT APPROVED`, `DEFER_TO_OWNER`.
