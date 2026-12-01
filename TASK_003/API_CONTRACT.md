# API contract

Kind: normative for synthetic service. Audience: future consumers. Purpose: versioned standalone API. Non-goals: no production auth, no direct DB, no RAG runtime, no production readiness.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`. `ApiService`, `openapi.json`, `openapi_document`, `API_VERSION=v1`, `openapi=3.1.0`. `VERIFIED` contract tests. No HTTP server/production. No real data. No direct DB. `ApiResponse`. `UNKNOWN` not exact. `EXACT` only with provenance and no conflict. No invented. `SYNTHETIC`.

## Future consumers

RAG, DeepVerifier, Legal Agents, legal apps, 8Giga later. No integration now. No runtime. Standalone. `BLOCKED_BY_OWNER`. `temporal-legal-intelligence-engine`. No direct internal DB. `docs`. `API`. `SYNTHETIC`.

## Endpoints (service methods + OpenAPI `/v1`)

- `GET /v1/instruments/{instrument_id}` -> `retrieve_legal_instrument`. `UNKNOWN` insufficient. `VERIFIED` synthetic.
- `GET /v1/provisions/{provision_id}` -> `retrieve_legal_provision`. `legal_date`. `transaction_time`. `VERIFIED`.
- `GET /v1/provisions/{provision_id}/at` -> `retrieve_provision_at_legal_date`. `VERIFIED`.
- `GET /v1/provisions/{provision_id}/bitemporal` -> `retrieve_provision_using_bitemporal_parameters`. `legal_date`, `transaction_time`. `VERIFIED`.
- `GET /v1/provisions/{provision_id}/compare` -> `compare_two_historical_versions`. `date_a`, `date_b`, `transaction_time`, page. `HistoricalComparison`. `VERIFIED`.
- `GET /v1/provisions/{provision_id}/amendments` -> `retrieve_amendment_history`. page. `VERIFIED`.
- `GET /v1/provisions/{provision_id}/repeals` -> `retrieve_repeal_history`. page. `VERIFIED`.
- `GET /v1/evidence/{version_id}` -> `retrieve_source_evidence`. `Provenance`. `VERIFIED`.
- `GET /v1/citations/{citation_id}` -> `retrieve_citation_references`. `LegalCitation`. `UNRESOLVED_AMENDMENT`. `VERIFIED`.
- `GET /v1/uncertainty/{provision_id}` -> `retrieve_uncertainty_and_conflict_details`. `VERIFIED`.
- `GET /v1/health` -> `health`. `production_ready=false`. `VERIFIED`.
- `retrieve_instrument`, `retrieve_legal_provision`, `retrieve_provision_at_legal_date`, `retrieve_provision_using_bitemporal_parameters`, `compare_two_historical_versions`, `retrieve_amendment_history`, `retrieve_repeal_history`, `retrieve_source_evidence`, `retrieve_citation_references`, `retrieve_uncertainty_and_conflict_details`. `SYNTHETIC`.

## Request/response contracts

`ApiResponse`: `data`, `uncertainty`, `evidence_ids`, `errors`, `page`, `api_version=v1`, `request_id`. `ApiError` `code`, `message`, `details`. `Page` `limit` 1..1000 default 50, `offset>=0`, `slice`. `pagination`. `legal_date` ISO date, `transaction_time` UTC `datetime`. `date_a/date_b`. `known_targets`. `AuthContext`. `SYNTHETIC`. No silent. `PARTIALLY_RECONSTRUCTED`, `UNKNOWN_EFFECTIVE_DATE`, `CONFLICTING_SOURCES`, `MISSING_BASELINE_TEXT`, `UNRESOLVED_AMENDMENT`, `INSUFFICIENT_EVIDENCE`, `EXACT`. `NOT_DETERMINED`. `UNKNOWN`. `no fabricated`. `SYNTHETIC`.

## `openapi.json`

OpenAPI `3.1.0`; `/v1`; version `v1`; `ApiResponse`, `ApiError`, `Page`; `bearerAuth`, `tenantHeader`; `security`. `x-api-versioning`, `x-authorization`, `x-tenant-isolation`, `x-audit-logs`. `api.OPENAPI_PATH`. `openapi_document`. `VERIFIED`. `openapi.json` generated. `json.dumps`. `SYNTHETIC`.

## Error model

`ApiError`. `400 bad request`, `401 auth required`, `403 forbidden`, `404 not found/insufficient`, `409 conflicting sources`, `200`. `UNKNOWN`, `UNRESOLVED`, `CONFLICTING`, `INSUFFICIENT_EVIDENCE`. No silent. `PermissionError`. `ValueError`. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Pagination

`Page`. `limit`, `offset`. `Page.slice`. OpenAPI `limit`, `offset`. `VERIFIED`. `SYNTHETIC`. no `next` link claim.

## Versioning policy

`/v1`, `API_VERSION=v1`, OpenAPI `info.version`. Additive changes preferred; breaking requires new version. `UNKNOWN` not silently. `DEFER_TO_OWNER`. `SYNTHETIC`. `NOT PRODUCTION`. `NO merge`.

## Authentication & authorization extension points

`AuthContext` actor, tenant, roles, scopes. `AuthorizationExtension.authorize`. `bearerAuth`, `tenantHeader`. `_check`. `audit`. `tenant_id`. `NOT PRODUCTION`. `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`. `PARTIALLY_IMPLEMENTED`. No secrets. `SYNTHETIC`. No direct DB. `DEFER_TO_OWNER`.

## Audit logs

`AuditRecord`, `append_audit`, `audit` callback. `Audit` append-only reference. No tamper-proof claim. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## `not direct DB`

`ApiService` receives `TemporalQueryEngine` value objects; no SQL. `SQLiteStorage` separate. `Storage` not exposed. `API` contracts stable. `SYNTHETIC`. No production.

## `NO LEGAL OPINION` `NO RAG` `NO PRODUCTION READINESS`
