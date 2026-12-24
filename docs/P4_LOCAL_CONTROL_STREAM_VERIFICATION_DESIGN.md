# P4.3 — Local Control Stream Verification Design

> **Status:** local, blocked-only verification-design contract. It names the safety scenarios that a separately
> authorized stream would need to prove for replay, reconnect, ordering, privacy, isolation, backpressure, and
> target-host acceptance. It is **not** a fixture runner, WebSocket test, route, listener, connection, credential,
> session, origin policy, load generator, browser/gateway test, target-hardware measurement, worker, source reader,
> model/shell/test interface, queue fanout, host action, deployment, or acceptance result.

## 1. Purpose and fail-closed boundary

P4.1 provides the only durable local control-event, snapshot, and bounded HTTP replay data. P4.2 records the
unresolved future stream policy and keeps `/ws` unregistered. P4.3 adds only a pure, strict design record:

| Item | Role | What it cannot do |
| --- | --- | --- |
| `config/local-control-stream-verification-design.schema.json` | Exact shape for an unexecuted verification matrix and future evidence slots. | It cannot supply test data, credentials, origins, commands, host names, routes, measurements, or a load profile. |
| `no7_api.local_control_stream_verification_design` | Canonical SHA-256 binding and semantic validation of fixed safety requirements. | It cannot create a fixture runner, open a socket, call HTTP, inspect a gateway, generate load, or collect evidence. |
| `validate_local_control_stream_verification_design` | Combines JSON Schema and semantic refusal checks. | It cannot turn a scenario into a pass/fail result, authorization, or deployment approval. |

A valid record returns only
`blocked_pending_service_authorization_and_acceptance_evidence`. That value is not evidence that any test ran;
every scenario, evidence slot, and measurement remains `not_run` or `not_collected`.

## 2. P4.1/P4.2 contract binding

The record binds only contract identities and fixed blocked states. It does not load an actual connection design,
P4.1 event body, P4.1 database row, browser configuration, or gateway configuration.

| Binding | Fixed requirement |
| --- | --- |
| P4.1 source | `local_control_event_envelope_v1`, `local_control_run_snapshot_v1`, and `local_control_http_replay_v1` only. Worker Event v1 and Kanbo envelopes remain excluded. |
| Cursor authority | `run_id`, `after_sequence`, `after_event_id`, in that exact server-derived order. |
| P4.2 policy | `local_control_stream_transport_design_v1` must remain `blocked_pending_owner_and_transport_evidence`. |
| Future path | `/ws` is named only as the blocked path; `transport_implementation_state` is `not_implemented`. |
| Data ownership | P4.1 persisted contiguous sequence and safe snapshot/replay remain the authority; no second ledger or stream-side history is designed. |

The P4.3 record cannot relax P4.2's unresolved credential/session/origin decision, its required project/run RBAC
revalidation, its safe metadata projection, or its disabled route/listener/connection state.

## 3. Synthetic fixture boundary

A unit-test sample for this schema is metadata describing a future test plan, not a live or simulated stream. The
contract fixes all of these values:

- fixture data scope is `synthetic_local_control_safe_metadata_only`;
- credentials, sessions, origins, actor identity, source/artifact/command/credential data, and cross-project payload
  are `not_present`;
- a network connection is `not_created`;
- fixture execution is `not_run`; and
- measurements/results are `not_collected`.

Unknown fields are rejected. Therefore a future test command, bearer token, origin URL, raw event payload, host
address, load target, measured latency, or claimed result cannot be smuggled into a P4.3 design record.

## 4. Canonical scenario matrix

All nine scenarios must appear once and in this canonical order. Every one remains `not_run`; the expected outcome
is a requirement for later separately authorized work, never an observed result.

| Scenario | Design-only required safety outcome | Collection mode |
| --- | --- | --- |
| Snapshot then events strictly after cursor | A snapshot precedes only events strictly later than its accepted cursor. | Metadata design review |
| Valid server cursor resume | Resume uses the exact run/sequence/event-ID cursor, not client project scope or clock. | Metadata design review |
| Invalid, stale, or gap cursor | A fresh safe snapshot plus bounded HTTP replay is required; no invented stream replay. | Metadata design review |
| Duplicate event-ID delivery | Clients must deduplicate by `event_id`. | Metadata design review |
| Project/run scope isolation | A subscription remains one project and one run. | Owner manual policy review |
| Privacy projection refusal | Unsafe fields and cross-project data remain excluded. | Owner manual policy review |
| Disconnect/reconnect atomicity | Evidence is required before a service claims snapshot/subscription atomicity. | Owner manual policy review |
| Slow-consumer/backpressure bounds | Fanout and load policy remain unselected; no load threshold or queue behavior is invented. | Owner manual policy review |
| Gateway/host/browser/load acceptance | Target hardware and browser evidence are required before measurement or acceptance. | Owner manual host acceptance |

The first four entries describe deterministic P4.1/P4.2 invariants that can be reviewed locally as metadata. They
do not emulate a WebSocket. The later entries deliberately remain external policy/host gates because a local test
cannot prove a selected identity policy, origin check, concurrency race, browser behavior, fanout/backpressure, or
target-hardware performance.

## 5. Evidence, authorization, and execution constraints

P4.3 has five opaque evidence slots: P4.1 cursor/snapshot fixture boundary, P4.2 auth/origin/RBAC refusal
requirements, snapshot/subscription atomicity, privacy/isolation/backpressure, and target-hardware/gateway/browser
load acceptance. Every slot is `not_collected`; its opaque reference is a future evidence label, never a path,
credential, log, measurement, or retained proof.

The Owner gate remains `not_recorded` and is limited to one gateway, one environment, and one verification plan.
`admin` and `owner` identify potential human approvers only; neither is an authorization to run a socket or load
test.

The execution constraints are hard-disabled: route registration, listener, connection attempt, stream service,
synthetic fixture runner, queue fanout, worker runtime, external network, source/model/shell/test capability, and
external dispatch are absent or disabled. Load generation is disabled and target hardware is `not_authorized`.

## 6. Local test scope and promotion barrier

`apps/api/tests/test_local_control_stream_verification_design.py` covers positive validation of the fully blocked
record, canonical digest binding, canonical cursor/scenario/evidence/Owner order, and refusal of credentials,
raw event bodies, route/connection/load execution, completion claims, transport implementation claims, and extra
nested execution fields. It also asserts that no `/ws` route is registered.

These are contract/refusal tests only. They do not prove authentication, origin matching, RBAC revalidation,
privacy filtering, snapshot/subscription atomicity, client isolation, fanout/backpressure, latency, browser behavior,
gateway behavior, host configuration, target-hardware capacity, or WebSocket functionality.

Before any actual P4.3 execution, an Owner/Admin must separately approve the exact service, environment, scope,
stop conditions, evidence retention, load profile, target hardware, browser/gateway policy, and rollback/containment
plan. The P4.2 credential/session/origin and route/host acceptance gates must also be satisfied first.

See the [P4.1 persistence contract](P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md),
[P4.2 transport design](P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md),
[unified gateway contract](UNIFIED_GATEWAY_CONTRACT.md), and
[native runtime/gateway boundary](NATIVE_RUNTIME_GATEWAY.md). This design does not override any of them.
