# P4.2 — Local Control Stream Transport Design

> **Status:** local, blocked-only design contract. It records prerequisites for a possible future authenticated
> WebSocket transport over P4.1 local control events. It is **not** a WebSocket implementation, route,
> listener, connection handler, credential/session implementation, queue, worker runtime, source/artifact reader,
> model/shell/test interface, external dispatcher, host operation, deployment, or acceptance result.

## 1. Purpose and fail-closed boundary

P4.1 already persists bounded local `control.*` metadata and exposes project-RBAC-scoped HTTP snapshot/replay
reads. P4.2 adds only a strict in-memory design-record validator:

| Item | Role | What it cannot do |
| --- | --- | --- |
| `config/local-control-stream-transport-design.schema.json` | Exact JSON shape for an unresolved transport design record. | It cannot configure a gateway, origin, credential, session, or route. |
| `no7_api.local_control_stream_transport_design` | Pure semantic checks, canonical SHA-256 binding, and a single blocked-state helper. | It has no FastAPI router, database access, WebSocket import, connection acceptance, header/origin inspection, fanout, or event emission. |
| `validate_local_control_stream_transport_design` | Combines JSON Schema and exact semantic validation. | It cannot make an Owner/Admin decision, collect evidence, or authorize a client. |

A valid record can return only
`blocked_pending_owner_and_transport_evidence`. The status is deliberately not a capability token, an
authorization result, or a claim that a browser can open a stream.

`/ws` and `/ws/*` therefore remain unavailable. P4.1's HTTP responses continue to say
`websocket_state: not_available`; the existing gateway contract continues to deny the path rather than silently
falling back to an unauthenticated or broad stream.

## 2. P4.1 binding and subscription scope

The design is intentionally separate from both the future worker Event v1 envelope and the signed Kanbo
cross-project envelope. It binds only the following P4.1 contract names and server-derived cursor fields:

| Design requirement | Fixed boundary |
| --- | --- |
| Event source | `local_control_event_envelope_v1` only; no worker-event-v1 or Kanbo event becomes stream input. |
| Checkpoint source | `local_control_run_snapshot_v1`, the P4.1 bounded latest safe-metadata snapshot. |
| Historical source | `local_control_http_replay_v1`, not a new stream-side history store. |
| Cursor triplet | `run_id`, `after_sequence`, `after_event_id`, in that exact order. It remains positional metadata, never a bearer grant. |
| Delivery order | Persisted, contiguous server sequence per run; opening delivery is a snapshot followed only by events strictly after the accepted cursor. |
| Subscription scope | Exactly one No7 project and one P4.1 logical run for a subscription. No broad tenant, cross-project, or wildcard subscription is designed. |

A future implementation must preserve P4.1 scope checks, including the run's project binding. The record requires
project-RBAC revalidation at **connect, subscribe, and reconnect**; it does not choose a new role mapping or
relax P4.1's non-disclosing and safe-output behavior. At this stage there is no connection on which to apply that
requirement, so `authorization_state` remains `not_authorized`.

## 3. Credentials, sessions, and exact origin are unresolved gates

The current API's OIDC support is HTTP Bearer authentication only. That fact does not authorize a WebSocket
credential transport. The P4.2 record fixes all of the following to unresolved/blocked values:

| Decision | Current required design value | Meaning |
| --- | --- | --- |
| WebSocket credential transport | `not_selected` | No query token, cookie/session, subprotocol, header adaptation, or other credential mechanism is selected by this repository. |
| Session policy | `not_selected` | There is no session creation, fixation/CSRF decision, expiry/renewal behavior, or browser sign-in assumption. |
| Authentication failure | `deny_without_fallback` | Missing or invalid future credentials must not downgrade to anonymous, HTTP replay, or a different project/run stream. |
| Allowed-origin source | `not_selected` | No host, deployment URL, wildcard, reflected origin, or environment setting has been invented. |
| Origin comparison | `required` exact match | A future selected source must compare the browser origin exactly; missing or invalid origin is denied. |
| Origin policy state | `not_configured` | There is no running allow-list to inspect or claim as accepted. |

These are Owner/Admin and deployment-policy decisions with browser/gateway evidence, not values that a local unit
test may fabricate. The schema rejects real origin strings, credential values, session fields, and unknown nested
fields so that a design record cannot be disguised as a configuration file.

## 4. Privacy projection and reconnect safety requirements

If a transport is later separately authorized, its outbound projection must remain
`local_control_safe_metadata_only`. It excludes actor identity, opaque U14 task documents, source/artifact,
command, credential, worker/agent/test data, and cross-project payload. Its filter policy is fixed-schema-only,
but its implementation state is explicitly `not_implemented`; a validator is not a runtime privacy filter.

The reconnect requirements are likewise a design target, not a completed delivery guarantee:

1. The authority for order is P4.1's persisted contiguous server sequence, never a client clock or client-supplied
   project scope.
2. Resume input must be server-validated as the exact run/sequence/event-ID cursor triplet.
3. A missing, invalid, or gap cursor requires a fresh safe snapshot and bounded HTTP replay; the design does not
   declare stream-side historical replay available.
4. Future clients must deduplicate by `event_id`.
5. Snapshot/subscription atomicity is `not_implemented` and reconnect tests are `not_run`. No record can claim
   that events arriving while a snapshot is taken are safe.

This preserves the distinction between a durable P4.1 checkpoint/replay contract and an eventual live transport.
It does not widen the P4.1 payload or create a second event ledger.

## 5. Required evidence and Owner gate

Every valid design record contains all six opaque evidence slots below. Each is fixed at `not_collected`; the
references are labels for future retained evidence, not host paths, credentials, logs, or proof that the evidence
exists.

| Required slot | Collection mode | What must later be demonstrated outside this process |
| --- | --- | --- |
| `oidc_websocket_credential_transport` | Owner manual policy review | A reviewed credential transport compatible with the selected identity provider and denial behavior. |
| `origin_allowlist_and_session_policy` | Owner manual policy review | Exact allowed origins, session/CSRF behavior if any, and refusal of absent/mismatched origin. |
| `project_rbac_subscription_revalidation` | Owner manual policy review | P4.1 tenant/project/run scope enforcement at connect, subscribe, and reconnect. |
| `snapshot_subscription_atomicity_and_cursor_replay` | Owner manual policy review | Atomic snapshot/cursor/subscription ordering and invalid/gap-cursor refusal behavior. |
| `privacy_projection_and_refusal_tests` | Owner manual policy review | Projection exclusions and negative tests for actor/task/source/credential/cross-project leakage. |
| `gateway_websocket_route_host_acceptance` | Owner manual host acceptance | Gateway/host/browser acceptance for the exact selected route and origin policy. |

The separate Owner authorization gate is also fixed at `not_recorded`. `admin` and `owner` merely identify who
could make a later scoped decision; neither role is an automatic stream grant. The required scope is one gateway,
one environment, and one reviewed stream contract. Local validation cannot replace that decision or the associated
host/browser evidence.

## 6. Deliberately absent capability

The design locks the future path name to `/ws` only to prevent ambiguous route claims. It also locks these present
states:

- route registration is `not_registered`;
- listener and connection acceptance are `disabled`;
- queue/fanout is `not_created`;
- worker runtime, source/model/shell/test capability, and external dispatch are `disabled`.

No P4.2 code imports FastAPI's WebSocket types, changes `main.py`, adds an API/OpenAPI route, changes P4.1
persistence, changes the gateway manifest, or operates a host. In particular, the validator must never be used as
evidence that `/ws` exists or that a browser origin is trusted.

## 7. Local test scope and promotion barrier

`apps/api/tests/test_local_control_stream_transport_design.py` covers positive validation of a fully blocked record,
canonical-digest binding, exact cursor/Owner/evidence-slot ordering, rejection of real origin/credential/route and
unsafe nested values, refusal of completion claims, and an assertion that no `/ws` route is registered. These are
local contract/refusal tests only; they do not test a socket, an IdP, a browser, a proxy, a gateway, a host, target
hardware, load, or external access.

Before any WebSocket implementation can be proposed, all six evidence areas need separately authorized, retained
results and a scoped Owner/Admin decision. The [P4.3 blocked verification design](P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md)
now records the canonical replay/reconnect/order/privacy/
isolation/backpressure/host-acceptance matrix, but it does not run a fixture or collect a result. A later
implementation must add its own negative/positive tests for actual authentication, exact origin comparison, P4.1
project/run revalidation, snapshot-to-subscription atomicity, replay/reconnect ordering, privacy refusal, client
isolation, bounded fanout/backpressure, and approved host/browser acceptance.

See [P4.1 persistence](P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md), the
[unified gateway contract](UNIFIED_GATEWAY_CONTRACT.md), and the
[native runtime/gateway boundary](NATIVE_RUNTIME_GATEWAY.md) for the contracts this design does not override.
