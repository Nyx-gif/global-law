"""Versioned API service contract and contract tests seam.

No web framework or production auth. Authentication/authorization are extension
points. Consumers use this service; they never receive database access.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Sequence

from .domain import AmendmentOperation, AuditRecord, EvidenceRecord, LegalCitation, LegalInstrument, ProvisionVersion, UncertaintyStatus, utc_now
from .query import HistoricalComparison, Provenance, QueryResult, TemporalQueryEngine
from .security import redact_secrets

API_VERSION = "v1"
OPENAPI_PATH = Path(__file__).resolve().parents[2] / "openapi.json"


@dataclass(frozen=True)
class Page:
    limit: int = 50
    offset: int = 0

    def __post_init__(self) -> None:
        if self.limit < 1 or self.limit > 1000:
            raise ValueError("limit must be 1..1000")
        if self.offset < 0:
            raise ValueError("offset must be >=0")

    def slice(self, items: Sequence[object]) -> tuple[object, ...]:
        return tuple(items[self.offset : self.offset + self.limit])


@dataclass(frozen=True)
class AuthContext:
    # "anonymous" is a placeholder, not an approved identity: the default-deny
    # authorizer below never treats it as authorized.
    actor: str = "anonymous"
    tenant_id: str | None = None
    roles: tuple[str, ...] = ()
    scopes: tuple[str, ...] = ()


@dataclass(frozen=True)
class AuthorizationDecision:
    """One recorded authorization decision (allow or deny), for the audit log."""

    action: str
    target_id: str
    actor: str | None
    allowed: bool
    reason: str
    context: AuthContext | None


@dataclass(frozen=True)
class ApiError:
    code: str
    message: str
    details: Mapping[str, object] | None = None


@dataclass(frozen=True)
class ApiResponse:
    data: object
    uncertainty: UncertaintyStatus | None = None
    evidence_ids: tuple[str, ...] = ()
    errors: tuple[ApiError, ...] = ()
    page: Page | None = None
    api_version: str = API_VERSION
    request_id: str | None = None


def _known_action(action: object) -> bool:
    # B1-F01: isinstance first; never `not in KNOWN_ACTIONS` on unhashable.
    return isinstance(action, str) and bool(action) and action in KNOWN_ACTIONS


#: Known actions; anything else is denied even before the authorizer runs.
KNOWN_ACTIONS = frozenset({
    "retrieve_instrument",
    "retrieve_legal_provision",
    "retrieve_bitemporal",
    "compare",
    "amendment_history",
    "repeal_history",
    "source_evidence",
    "citation",
    "uncertainty",
    "health",
})


class AuthorizationExtension:
    """Default-deny authorization extension point.

    The base implementation denies every request, so an ``ApiService``
    constructed without an explicit authorizer grants nothing.  A request is
    denied when there is no authorizer, no context, an unknown action, or an
    unapproved actor/target.  Production authorization policy is an owner
    decision (OD-SEC-001/OD-AUTH); only an explicitly injected authorizer can
    ever allow, and :class:`AllowAllAuthorizationExtension` exists solely for
    tests -- it is never used implicitly.
    """

    def authorize(self, context: AuthContext, action: str, target_id: str) -> bool:
        return False


class AllowAllAuthorizationExtension(AuthorizationExtension):
    """TEST ONLY: allows every request.  Never instantiated implicitly.

    Injecting this class is an explicit statement that authorization is out
    of scope for the caller (unit tests, synthetic fixtures).
    """

    def authorize(self, context: AuthContext, action: str, target_id: str) -> bool:
        return True


class ApiService:
    def __init__(
        self,
        engine: TemporalQueryEngine,
        authorizer: AuthorizationExtension | None = None,
        audit: Callable[[AuthorizationDecision], None] | None = None,
        instruments: Sequence[LegalInstrument] = (),
    ) -> None:
        self.engine = engine
        # None means "no authorizer": every request is denied, never allowed.
        self.authorizer = authorizer
        self.audit = audit
        self.instruments = tuple(instruments)

    def _check(self, context: AuthContext | None, action: str, target_id: str) -> None:
        if context is None or not isinstance(context, AuthContext):
            allowed, reason = False, "missing authorization context"
        elif self.authorizer is None:
            allowed, reason = False, "no authorizer configured (default deny)"
        elif not target_id or not isinstance(target_id, str) or not _known_action(action):
            allowed, reason = False, "unknown action" if not _known_action(action) else "unknown action or empty target"
        else:
            try:
                authorizer_result = self.authorizer.authorize(context, action, target_id)
            except Exception:
                # An authorizer that errors fails CLOSED, is audited, and is
                # surfaced as PermissionError (never propagated raw / no loss).
                allowed, reason = False, "authorizer error"
            else:
                # Only an explicit boolean True grants; any truthy non-bool,
                # "false", 1, etc. is treated as deny.
                allowed = authorizer_result is True
                reason = (
                    "granted by authorizer"
                    if allowed
                    else "denied by authorizer: actor, action or target not approved"
                )
        decision = AuthorizationDecision(
            action=action,
            target_id=target_id,
            actor=context.actor if isinstance(context, AuthContext) else None,
            allowed=allowed,
            reason=reason,
            context=context if isinstance(context, AuthContext) else None,
        )
        if self.audit:
            self.audit(decision)
        if not allowed:
            raise PermissionError(f"not authorized: {reason} (action={action!r}, target={target_id!r})")

    def retrieve_instrument(self, instrument_id: str, context: AuthContext | None = None) -> ApiResponse:
        self._check(context, "retrieve_instrument", instrument_id)
        instrument = next((item for item in self.instruments if item.instrument_id == instrument_id), None)
        if instrument is None:
            return ApiResponse(data=None, uncertainty=UncertaintyStatus.INSUFFICIENT_EVIDENCE, errors=(ApiError("INSUFFICIENT_EVIDENCE", "no verified instrument in synthetic engine"),), api_version=API_VERSION)
        return ApiResponse(data=instrument, evidence_ids=instrument.source_ids, api_version=API_VERSION)

    def retrieve_legal_instrument(self, instrument_id: str, context: AuthContext | None = None) -> ApiResponse:
        return self.retrieve_instrument(instrument_id, context)

    def retrieve_legal_provision(self, provision_id: str, legal_date: date | str, transaction_time: datetime | None = None, context: AuthContext | None = None) -> ApiResponse:
        self._check(context, "retrieve_legal_provision", provision_id)
        result = self.engine.retrieve_provision_as_of(provision_id, legal_date, transaction_time)
        return _from_query(result)

    def retrieve_provision_at_legal_date(self, provision_id: str, legal_date: date | str, transaction_time: datetime | None = None, context: AuthContext | None = None) -> ApiResponse:
        return self.retrieve_legal_provision(provision_id, legal_date, transaction_time, context)

    def retrieve_provision_using_bitemporal_parameters(self, provision_id: str, legal_date: date | str, transaction_time: datetime, context: AuthContext | None = None) -> ApiResponse:
        self._check(context, "retrieve_bitemporal", provision_id)
        return _from_query(self.engine.retrieve_bitemporal(provision_id, legal_date, transaction_time))

    def compare_two_historical_versions(self, provision_id: str, date_a: date | str, date_b: date | str, transaction_time: datetime | None = None, context: AuthContext | None = None, page: Page | None = None) -> ApiResponse:
        self._check(context, "compare", provision_id)
        comparison = self.engine.compare(provision_id, date_a, date_b, transaction_time)
        return ApiResponse(data=comparison, uncertainty=comparison.uncertainty, evidence_ids=comparison.evidence_ids, page=page or Page(), api_version=API_VERSION)

    def retrieve_amendment_history(self, target_id: str, context: AuthContext | None = None, page: Page | None = None) -> ApiResponse:
        self._check(context, "amendment_history", target_id)
        ops = self.engine.amendment_history(target_id)
        pg = page or Page()
        return ApiResponse(data=pg.slice(ops), page=pg, api_version=API_VERSION)

    def retrieve_repeal_history(self, target_id: str, context: AuthContext | None = None, page: Page | None = None) -> ApiResponse:
        self._check(context, "repeal_history", target_id)
        ops = self.engine.repeal_history(target_id)
        pg = page or Page()
        return ApiResponse(data=pg.slice(ops), page=pg, api_version=API_VERSION)

    def retrieve_source_evidence(self, version: ProvisionVersion, context: AuthContext | None = None) -> ApiResponse:
        self._check(context, "source_evidence", version.version_id)
        provenance = self.engine.provenance(version)
        return ApiResponse(data=provenance, evidence_ids=provenance.evidence_ids, api_version=API_VERSION)

    def retrieve_citation_references(self, citation: LegalCitation, known_targets: set[str] | None = None, context: AuthContext | None = None, page: Page | None = None) -> ApiResponse:
        self._check(context, "citation", citation.citation_id)
        resolved = self.engine.resolve_citation(citation, known_targets)
        return ApiResponse(data=resolved, uncertainty=resolved.resolution_status, evidence_ids=(resolved.evidence_id,) if resolved.evidence_id else (), page=page or Page(), api_version=API_VERSION)

    def retrieve_uncertainty_and_conflict_details(self, provision_id: str, legal_date: date | str, transaction_time: datetime | None = None, context: AuthContext | None = None) -> ApiResponse:
        self._check(context, "uncertainty", provision_id)
        result = self.engine.retrieve_provision_as_of(provision_id, legal_date, transaction_time)
        return _from_query(result)

    def health(self, context: AuthContext | None = None) -> ApiResponse:
        # Liveness still goes through the same default-deny decision so that
        # every API entry point is authorized and audited uniformly.
        self._check(context, "health", "health")
        return ApiResponse(data={"status": "ok", "version": API_VERSION, "production_ready": False}, api_version=API_VERSION)


def _from_query(result: QueryResult) -> ApiResponse:
    errors = () if result.uncertainty == UncertaintyStatus.EXACT else (ApiError(result.uncertainty.value, result.reason or result.uncertainty.value),)
    return ApiResponse(data=result, uncertainty=result.uncertainty, evidence_ids=result.evidence_ids, errors=errors, api_version=API_VERSION)


def storage_audit_recorder(append_audit: Callable[[AuditRecord], None]) -> Callable[[AuthorizationDecision], None]:
    """Bridge every authorization decision into an append-only audit log.

    The caller supplies ``Storage.append_audit``; each decision (allow or
    deny) becomes one immutable :class:`AuditRecord` whose details carry the
    decision, the reason and the context identity.  Recording happens before
    the caller raises, so denials are never lost.
    """
    sequence = 0

    def record(decision: AuthorizationDecision) -> None:
        nonlocal sequence
        sequence += 1
        context = decision.context
        # B8: never persist secret-like material into the append-only audit log.
        safe = lambda v: redact_secrets(str(v))  # noqa: E731
        details = {
            "decision": "ALLOW" if decision.allowed else "DENY",
            "reason": safe(decision.reason),
            "actor": safe(decision.actor or "missing-context"),
            "tenant_id": safe((context.tenant_id if context is not None else None) or ""),
            "roles": safe(",".join(context.roles) if context is not None else ""),
            "scopes": safe(",".join(context.scopes) if context is not None else ""),
        }
        append_audit(
            AuditRecord(
                audit_id=f"authz-{safe(decision.action)}-{sequence}-{utc_now().timestamp()}",
                actor=details["actor"],
                action=safe(f"authorization.{decision.action}"),
                target_id=safe(decision.target_id),
                occurred_at=utc_now(),
                details=details,
                tenant_id=(redact_secrets(context.tenant_id) if context is not None and context.tenant_id else None),
            )
        )

    return record


def openapi_document() -> dict[str, object]:
    return {
        "openapi": "3.1.0",
        "info": {"title": "Temporal Legal Intelligence Engine", "version": API_VERSION, "description": "Standalone independent temporal legal API. No direct database access. No production readiness."},
        "servers": [{"url": "/v1"}],
        "paths": {
            "/v1/instruments/{instrument_id}": {"get": _op("retrieveLegalInstrument", "Retrieve legal instrument", "instrument_id")},
            "/v1/provisions/{provision_id}": {"get": _op("retrieveLegalProvision", "Retrieve legal provision", "provision_id", legal_date=True)},
            "/v1/provisions/{provision_id}/at": {"get": _op("retrieveProvisionAtLegalDate", "Retrieve provision at legal date", "provision_id", legal_date=True)},
            "/v1/provisions/{provision_id}/bitemporal": {"get": _op("retrieveProvisionUsingBitemporalParameters", "Retrieve provision as known at transaction time", "provision_id", legal_date=True, transaction_time=True)},
            "/v1/provisions/{provision_id}/compare": {"get": _op("compareTwoHistoricalVersions", "Compare two historical versions", "provision_id", legal_date=True, date_b=True, page=True)},
            "/v1/provisions/{provision_id}/amendments": {"get": _op("retrieveAmendmentHistory", "Retrieve amendment history", "provision_id", page=True)},
            "/v1/provisions/{provision_id}/repeals": {"get": _op("retrieveRepealHistory", "Retrieve repeal history", "provision_id", page=True)},
            "/v1/evidence/{version_id}": {"get": _op("retrieveSourceEvidence", "Retrieve source evidence", "version_id")},
            "/v1/citations/{citation_id}": {"get": _op("retrieveCitationReferences", "Retrieve citation references", "citation_id", page=True)},
            "/v1/uncertainty/{provision_id}": {"get": _op("retrieveUncertaintyAndConflictDetails", "Retrieve uncertainty and conflict details", "provision_id", legal_date=True)},
            "/v1/health": {"get": {"operationId": "health", "responses": {"200": {"description": "ok"}, "401": {"description": "authentication required"}, "403": {"description": "forbidden"}}}},
        },
        "components": {
            "schemas": {
                "ApiError": {"type": "object", "required": ["code", "message"], "properties": {"code": {"type": "string"}, "message": {"type": "string"}, "details": {"type": "object"}}},
                "Page": {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 1000, "default": 50}, "offset": {"type": "integer", "minimum": 0, "default": 0}}},
                "ApiResponse": {"type": "object", "properties": {"data": {}, "uncertainty": {"type": "string"}, "evidence_ids": {"type": "array", "items": {"type": "string"}}, "errors": {"type": "array", "items": {"$ref": "#/components/schemas/ApiError"}}, "page": {"$ref": "#/components/schemas/Page"}, "api_version": {"type": "string"}, "request_id": {"type": "string"}}},
            },
            "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer"}, "tenantHeader": {"type": "apiKey", "in": "header", "name": "X-Tenant-ID"}},
        },
        "security": [{"bearerAuth": []}],
        "x-api-versioning": "path version /v1; additive changes preferred; breaking changes require new version",
        "x-authorization": "Default deny: every operation requires an explicit AuthContext and an injected AuthorizationExtension; no authorizer, missing context, unknown action or unapproved actor/target is denied. AllowAllAuthorizationExtension is test-only and never implicit. Production auth is an owner decision (OD-SEC-001).",
        "x-tenant-isolation": "tenant_id extension; production isolation not claimed",
        "x-audit-logs": "every authorization decision (allow and deny) is passed to the audit callback with action, target, actor and reason; SQLite append-only audit table in reference storage",
    }


def _op(operation_id: str, summary: str, target_name: str, *, legal_date: bool = False, transaction_time: bool = False, date_b: bool = False, page: bool = False) -> dict[str, object]:
    params = [{"name": target_name, "in": "path", "required": True, "schema": {"type": "string"}}]
    if legal_date:
        params.append({"name": "legal_date", "in": "query", "required": operation_id not in {"retrieveLegalProvision", "retrieveSourceEvidence", "retrieveCitationReferences"}, "schema": {"type": "string", "format": "date"}})
    if transaction_time:
        params.append({"name": "transaction_time", "in": "query", "required": True, "schema": {"type": "string", "format": "date-time"}})
    if date_b:
        params.append({"name": "date_b", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}})
    if page:
        params.extend([{"name": "limit", "in": "query", "schema": {"$ref": "#/components/schemas/Page/properties/limit"}}, {"name": "offset", "in": "query", "schema": {"$ref": "#/components/schemas/Page/properties/offset"}}])
    return {"operationId": operation_id, "summary": summary, "parameters": params, "responses": {"200": {"description": "success", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiResponse"}}}}, "400": {"description": "bad request", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}}, "401": {"description": "authentication required"}, "403": {"description": "forbidden"}, "404": {"description": "not found or insufficient evidence"}, "409": {"description": "conflicting sources"}}}
