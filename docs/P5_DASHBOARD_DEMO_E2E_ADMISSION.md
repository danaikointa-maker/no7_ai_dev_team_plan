# P5.3 — Dashboard Demo and E2E Pilot Admission

> **Status:** local, blocked-only preparation contract. It records the missing authoritative event/approval
> model, approved pilot, demo-truthfulness, scope/RBAC/privacy/refusal, workflow/E2E, evidence, and
> Owner/Admin prerequisites for P5.3. It is **not** a demo, a pilot, an E2E runner, a browser test, a source
> selection, a route, a UI, a database model, a materialized read model, a subscription, a WebSocket, or a
> live-state claim.

## 1. Purpose and fail-closed boundary

P5.3 says that a future demo must be visibly distinct from live state and that an eventual workflow needs real
onboarding, task-filtering, approval, and audit evidence. Those prerequisites do not currently exist in the
repository. This contract keeps that absence explicit instead of letting a dashboard fixture turn into an
unlabeled demo or an invented end-to-end result.

| Item | Role | What it cannot do |
| --- | --- | --- |
| `config/dashboard-demo-e2e-admission.schema.json` | Defines the exact JSON form of one blocked P5.3 prerequisite record. | It cannot select a source/model/pilot, contain test data, configure a browser, or claim a result. |
| `no7_api.dashboard_demo_e2e_admission` | Performs pure semantic checks, canonical SHA-256 binding, and returns one blocked state. | It has no FastAPI router, database, filesystem, browser, HTTP client, worker, WebSocket, poller, or dispatch import. |
| `validate_dashboard_demo_e2e_admission` | Combines JSON Schema and semantic validation. | It cannot create a demo, label a UI, start E2E automation, grant access, collect evidence, or make an Owner/Admin decision. |

The only valid result is
`blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence`. It is not a pilot admission,
a capability token, a demo-success result, or a statement that the dashboard has live state.

The JSON Schema uses `additionalProperties: false` at every nested level. The semantic validator also checks
exact fields, canonical evidence/Owner ordering, bounded opaque references, immutable blocked values, and the
digest. Calling the pure helper directly cannot turn a Python-only tuple or an expanded object into a valid
contract.

## 2. Existing P5 and P4 boundaries remain authoritative only where already stated

The record binds the current dashboard facts without extending them:

| Existing boundary | Required value in P5.3 preparation |
| --- | --- |
| P5 board data | `local_control_run_snapshots` only |
| Board scope | one project per HTTP request |
| Board transport | HTTP read-only |
| WebSocket/live progress | unavailable |
| P4.2/P4.3 design records | not authoritative dashboard data |
| P5 read-model extension admission | still blocked pending source/RBAC/privacy/Owner evidence |

No P5.3 field may reinterpret a P4.1 checkpoint, `stream_state`, local `run_id`, U14 control record, P4.2/P4.3
design requirement, or an empty response as worker execution, activity, assignment, approval result, pilot
success, browser acceptance, or a live stream.

The current P5.1/P5.2 board is unchanged. This contract adds no route, parameter, cursor, retry, poller,
subscription, demo panel, demo data, or E2E script.

## 3. Authoritative model and pilot are deliberately unselected

All of the following stay `not_selected` in a valid record:

- persisted event authority;
- persisted approval authority;
- event/approval linkage;
- pilot tenant/project scope;
- pilot repository; and
- retention/model semantics.

Runtime/stream and cross-project inputs are explicitly excluded. This prevents an eventual demo from using a
browser session, worker, queue, log stream, P4.2/P4.3 design record, source tree, or external system as a
shortcut around an approved persisted model.

The contract does not name a pilot repository, tenant, project, user, URL, host, path, credential, source
artifact, event payload, approval decision, or test data. Its opaque evidence references are labels only; they
are not proof that a reviewed item exists.

## 4. Demo truthfulness is a requirement, not an implementation

A valid preparation record fixes these states:

| Control | Fixed state | Meaning |
| --- | --- | --- |
| Demo mode | `not_created` | There is no demo page or data fixture. |
| Label requirement | `required_before_any_implementation` | A future demo must have an unambiguous label before code is proposed. |
| Demo label copy | `not_selected` | No wording has been approved or rendered. |
| Live-state claim | `not_available` | A demo cannot be represented as current activity, progress, queue state, or execution. |
| Synthetic fixture | `not_created` | No fabricated rows, actors, tasks, approvals, or worker events are generated. |
| Demo/live equivalence | `forbidden` | A demo may never silently substitute for a live source. |
| Refusal/unavailable rendering | `must_not_render_as_demo_success` | Refused, malformed, unavailable, or empty data cannot be painted as successful demo state. |
| Live transport | `not_available` | No WebSocket, stream, or polling claim exists. |

These values are a design guard, not a product decision, localization result, accessibility result, or browser
acceptance result. Any future label/copy, safe demo fixture, and live-state separation behavior requires its own
reviewed implementation contract.

## 5. Workflow and E2E prerequisites remain unrun

The P5.3 exit mentions onboarding, task filtering, approval, and audit readout. In this contract each workflow
is `not_selected`; browser E2E execution is `not_run`; pilot environment and cleanup are unselected; and test
data creation is `not_created`.

Consequently, this repository has not run a browser, changed an onboarding record, created a task, filtered a
remote task list, displayed an approval outcome, read a pilot audit row, or cleaned up pilot data as P5.3
evidence. A future E2E design must state whether it is read-only or which separately authorized mutations/test
data are needed, how scope and cleanup are controlled, and what unavailable/refused cases look like.

## 6. RBAC, privacy, and refusal boundary

The current record requires non-disclosing denial but leaves the future pilot scope/RBAC, safe projection, and
refusal contracts unselected. It retains the following exclusions:

- raw event payload and actor identity;
- approval outcome, pending a separate approved safe-projection contract;
- opaque documents, source, artifacts, commands, and credentials;
- cross-project payload; and
- any unimplemented privacy filter.

The preparation is read-only and non-mutating. It cannot create an audit record, task, approval, demo fixture,
materialization, queue, subscription, browser test, worker, or external action. A passing local validator is not
a runtime privacy filter or an authorization decision.

## 7. Evidence and Owner/Admin gate

Every record contains the following six opaque evidence slots in canonical order, all fixed at
`not_collected`:

| Future evidence slot | Collection mode | What must later exist outside this process |
| --- | --- | --- |
| `authoritative_persisted_event_and_approval_model` | Owner manual policy review | Reviewed persisted event/approval authority, linkage, retention, and safe projection rationale. |
| `approved_pilot_tenant_project_repository_scope` | Owner manual policy review | One approved pilot tenant/project/repository scope and its prohibitions. |
| `demo_truthfulness_label_and_live_state_separation` | Owner manual policy review | Reviewed demo label/copy, synthetic-data policy if any, and refusal/live-state separation behavior. |
| `scope_rbac_safe_projection_and_non_disclosure_refusal` | Owner manual policy review | Scoped access, safe fields, privacy exclusions, and negative non-disclosure refusal evidence. |
| `onboarding_task_filtering_approval_audit_e2e_design` | Owner manual policy review | Bound E2E workflow, test-data/mutation/cleanup policy, stop conditions, and expected refusal cases. |
| `owner_product_browser_accessibility_pilot_review` | Owner manual browser/accessibility review | Product, browser, and accessibility review/acceptance for the exact pilot surface. |

The Owner/Admin gate stays `not_recorded`. `admin` and `owner` merely identify eligible future approvers; they
receive neither data access nor authority to run a demo/E2E workflow from this record. The approval scope is one
demo/E2E pilot and one persisted event/approval model, so it cannot be reused for another pilot, source, or UI.

## 8. Deliberately absent capability and promotion barrier

The following remain absent: route registration, migration, read-model materialization, demo UI, synthetic
fixture, E2E runner, browser automation, poller/subscription, WebSocket, live progress, worker/runtime,
source/model/shell/test path, and external dispatch. No evidence record, Owner/Admin authorization, pilot,
network operation, or browser operation is persisted or executed by this work.

`apps/api/tests/test_dashboard_demo_e2e_admission.py` verifies a fully blocked record, digest binding,
canonical evidence/Owner order, rejection of source/demo/synthetic/E2E/completion claims, direct-call
JSON-shape refusal, and absence of a demo/E2E admission route. CI parses the schema. Those tests do not prove
an event/approval model, pilot, demo label, fixture, browser, accessibility outcome, E2E workflow, or human
decision exists.

Before P5.3 implementation can be proposed, a separate versioned contract must select and bind the persisted
event/approval model and one approved pilot; define safe projection, scoped RBAC and non-disclosing refusal;
specify demo labeling and unavailable behavior; define E2E/test-data/cleanup/stop conditions; retain the six
evidence areas; and record a scoped Owner/Admin decision. Only then can a separately reviewed demo/UI/E2E
implementation and authorized acceptance work begin.

See [the P5 persisted board boundary](P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md),
[dashboard read-model extension admission](P5_DASHBOARD_READ_MODEL_ADMISSION.md),
[P4.2 transport design](P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md),
[P4.3 verification design](P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md), and
[security notes](SECURITY_NOTES.md).
