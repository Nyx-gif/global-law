# 05 — Default-deny API authorization (OD-SEC-001 / OD-AUTH)

Phase 05 of TASK 003-A. Defect: `AuthorizationExtension.authorize()` returned
`True` unconditionally; a missing context became an anonymous `AuthContext()`
and was allowed; the audit callback fired only on allow; `health()` bypassed
the check entirely.

## Defect evidence (pre-fix)

- `api.py`: `class AuthorizationExtension: def authorize(...): return True`.
- `api.py`: every method did `ctx = context or AuthContext()` before `_check`.
- `api.py`: `_check` audited only after an allow decision.
- `api.py`: `health()` performed no check at all.

## Fix

- `AuthorizationExtension` is now default-deny: the base `authorize()`
  returns `False`. No authorizer configured ⇒ every request denied.
- `AllowAllAuthorizationExtension` is an explicit, documented TEST-ONLY
  override; it is never instantiated implicitly anywhere in the code.
- `_check(context, action, target_id)` denies, in order: missing context,
  no authorizer, unknown (empty) action, unapproved actor/action/target.
- `AuthContext()` default `actor="anonymous"` is documented as a placeholder,
  not an approved identity.
- Every decision (allow **and** deny) is passed to the audit callback as an
  `AuthorizationDecision(action, target_id, actor, allowed, reason, context)`
  before the `PermissionError` is raised — denials are auditable.
- `health(context)` now goes through the same `_check`; there is no
  unauthenticated entry point.
- OpenAPI: `x-authorization` states default-deny and the test-only allow-all;
  `x-audit-logs` states that both allow and deny decisions are recorded;
  `/v1/health` documents `401`/`403` like every other operation.
  `openapi.json` regenerated; a test asserts it equals `openapi_document()`.

## Regression tests

- `tests/test_api_authorization.py` — 18 tests: no authorizer denies;
  missing context denies even with allow-all; unknown action, unapproved
  target, unapproved actor each deny; anonymous is not approved by the base
  authorizer; explicit approval allows; allow-all is never implicit; health
  requires authorization; audit captures allow, deny, missing-context and
  no-authorizer decisions with action/target/actor/reason/context; published
  OpenAPI equals the code, documents default-deny, and every operation has
  401+403 responses with the security scheme present.
- `tests/test_query_api.py`: the two `ApiService(...)` construction sites now
  inject `AllowAllAuthorizationExtension` explicitly and pass an explicit
  `AuthContext` — the previously implicit allow path is gone.

## Verification

- Engine suite: `Ran 165 tests / OK` (147 before + 18 new).
- Full suite: see phase commit message.
- `compileall` rc=0.

Action label: `IMPLEMENTED_WITH_CONDITIONS`. Condition: production
authentication/authorization/tenant policy remains an owner decision
(OD-SEC-001, `BLOCKED_BY_AUTHORIZATION`); this phase delivers the default-deny
mechanism and its audit trail, not a production identity provider.
