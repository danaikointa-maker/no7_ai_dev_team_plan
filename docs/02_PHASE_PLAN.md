# Phase-by-phase Plan for VS Code AI Builder

> **Navigation / historical numbering:** This plan's Phase 0–10 IDs are distinct
> from `docs/unified/01-MASTER-PLAN.md` Phase 0–12. Do not match them by number
> alone. The unified master plan is canonical for the current integration;
> see `docs/unified/22-PLAN-AUDIT.md` for overlap, decisions and open gates.
> Historical instructions to select authority or template-use rights are not
> a reason to reopen decisions already recorded, nor do they grant deployment.

> Do not attempt all phases as one uncontrolled code modification. Each phase is a bounded PR/change with acceptance tests and review.

แผนการเดินงานต่อเนื่องของ 29 workstreams ที่ยังเหลือ พร้อม dependency, external gate และลำดับ
code-only อยู่ที่ [`CONTINUOUS_ROADMAP_29.md`](CONTINUOUS_ROADMAP_29.md). เอกสารนั้นไม่ใช่ authorization
ให้เริ่ม source/host/worker/deployment action ที่ยัง blocked

## Phase 0 — Discovery, baseline and risk inventory
- Detect OS, toolchain, repo state, existing services, ports, models, existing MCPs.
- Inventory user projects and paths without modifying source.
- Verify source-template provenance/license before copying, publishing or deploying a derivative.
- Create a read-only recovery point before a batch changes the authoritative checkout.
- Identify runtime limits (native Windows notebook, VM100 Ubuntu, no Docker/WSL2 requirement) and inspect VM100 only with approved credentials/health endpoints.
- Choose FastAPI for orchestration; document integration with other project stacks.
- Draft ADRs, threat model, baseline test plan, database schema.
**Exit:** architecture signoff, baseline commands reproducible, source/license status recorded, no source modified.

## Phase 1 — Monorepo and reproducible runtime
- Workspace, TypeScript, Python env, lint, formatter, unit test, optional Compose dev services, env example, migrations.
- Native Windows runtime configuration, Caddy loopback HTTPS, Cloudflare Tunnel templates and health checks without requiring Docker or WSL2.
- GitHub workflow for lint/test, README, development scripts, health checks.
- Avoid embedding credentials in config; create secret injection placeholders.
**Exit:** native local-only gateway passes Caddy validation and trusted-local-CA acceptance on Windows; optional Compose remains reproducible where supported; CI smoke passes.

## Phase 2 — API, identity, project registry
- Login/auth sessions or OAuth, RBAC, project/tenant isolation, audit logs.
- Project register/update, repository validation, ownership and read-only inspect.
- DB migrations, REST OpenAPI, contract tests.
**Exit:** unauthorized/cross-project access is rejected; onboarding test passes.

## Native gateway implementation batches (authoritative delivery track)

This track is part of the phases below; it does not authorize worker execution, public AI control, automatic
GitHub changes, source copying, or production deployment. Every batch contains five bounded tasks and ends with
recorded evidence before the next batch starts.

### Batch G1 — source and native-runtime foundation

1. Audit the authoritative checkout, source references, licenses, ports, tools and VM100 reachability without mutation.
2. Create a local recovery bundle for the authoritative Git commit.
3. Add a versioned central runtime config/schema and fail-closed validator for development, staging and production.
4. Generate loopback-only Caddy and verified-TLS cloudflared configuration; do not start a tunnel or service.
5. Add read-only source/gateway audit, Windows setup/status scripts, documentation and regression tests.

**Current evidence:** implemented in the authoritative checkout; Linux tests validate generated contracts. Native
Windows Caddy/cloudflared, source license, Cloudflare Access, VM100 and public-domain acceptance remain open.

### Batch G2 — licensed frontend and native lifecycle integration

1. Obtain and record approved Kanbo/Lamplark source provenance and canonical paths.
2. Configure Kanbo as the root production shell and add authorized Network/Cloudflare Settings UI backed by real status.
3. Configure Lamplark `basePath=/office`, relative API access, asset audit and production build verification.
4. Add project-owned Windows start/stop/restart/test/doctor scripts with PID ownership checks and no global service control. **Implemented as code; Windows execution remains an acceptance gate.**
5. Add exact CORS/OIDC redirect/CSRF/session configuration and integration tests for local/public host boundaries.

### Batch G3 — VM100 staging and controlled production readiness

1. Inspect VM100 resources and existing services with approved SSH access; reserve isolated paths, ports and credentials.
2. Add Ubuntu setup/deploy/rollback/health/backup scripts and scoped systemd units: production under `/opt/no7-officer`, isolated staging under `/opt/no7-officer-stage`. **Scaffold implemented; VM100 execution is still blocked.**
3. Deploy staging only after source, database/Redis isolation and gateway tests pass.
4. Execute Cloudflare DNS/Access/tunnel acceptance against staging; keep origin TLS verification enabled.
5. Run backup/restore, rollback, security and end-to-end evidence collection; request explicit production approval.

### Batch G4 — approved production deployment and post-deploy QA

1. Recheck production approval, release hash, license record, secrets injection and VM100 capacity.
2. Deploy only the reviewed production build and project-owned systemd units.
3. Verify local HTTPS, public Access, gateway routes, RBAC/audit, persistence and non-exposure of internal ports.
4. Verify restart/recovery, backup, rollback and connection-log evidence.
5. Mark only evidenced acceptance gates complete; leave WebSocket/agent execution disabled until separately implemented.

## Phase 3 — Orchestration MVP
- **Batch U1 implemented locally:** proposal-only Unified Work intake/plan contracts, department dependency graph and fail-closed lifecycle/approval validator. U7 later persists a narrow validated metadata subset, but U1 still adds no queue, worker, source access, Kanbo mutation or external action; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U2 implemented locally:** provenance-bound metadata-only inventories and deterministic, project-scoped reconciliation reports for new/changed/missing/stale work. It has no source adapter, database persistence, queue, Kanbo/Lamplark mutation or external action; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U3 implemented locally:** owner/admin-selected and approved Kanbo `create_task` proposal contract bound to plan/work-package digest and idempotency key. Its adapter state is a hard `disabled`; no Kanbo client, transport, persistence, queue or mutation exists; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U4 implemented locally:** redacted metadata-only implementation/QA/security evidence and independent QC gate contracts. A pass can report `ready_for_delivery`, but delivery dispatch is hard `disabled`; U7 persists only validated metadata/references, not an artifact store, test runner, queue, mutation or external handoff; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U5-R implemented locally:** immutable-batch and Docker Desktop + WSL2 readiness contract with deny-by-default policies, but its execution and host-acceptance states are hard-blocked. It has no Docker/WSL invocation, worker, source mount, command, persistence, queue or external action; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U6-R implemented locally:** QC-passed handoff, Owner/Admin delivery authorization, release/rollback reference contract with publication and external dispatch hard-blocked. It has no GitHub client, release publisher, deployment, notification, persistence, queue or external handoff; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U7 implemented locally:** tenant/project-scoped immutable local persistence/API for validated intake, plan/approval, evidence and QC metadata. It verifies cross-record scope, approved-plan/evidence gates, human identity/role bindings and writes audit rows, while still having no worker, shell, source/artifact reader, Kanbo mutation, GitHub, release, deploy, notification or external delivery path; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U8 implemented locally:** a metadata-only U5 host-acceptance preparation contract/checklist binds an existing blocked U5 readiness digest to uncollected Owner/Admin, Windows/Docker Desktop/WSL2/virtualization, canonical-source/license/worktree and isolation-policy evidence slots. Approval stays `not_recorded`, every evidence slot stays `not_collected`, policy verification stays `not_run`, and worker/source-mount/external dispatch stay disabled. It starts no Docker/WSL/container/worker/shell/source mount/network action and does not constitute host acceptance or pilot authorization; see `ISOLATED_EXECUTION_HOST_ACCEPTANCE.md`.
- **Batch U9 implemented locally:** a metadata-only unified browser-gateway acceptance-preparation contract/checklist binds one environment/reviewed release to fixed Kanbo `/`, Lamplark `/office`, No7 `/api` routes, unrecorded Owner/Admin approval, uncollected Kanbo/Lamplark source-license-build and Windows/Caddy/local-CA/route-boundary evidence slots. WebSocket and external access remain disabled; no Caddy/service/tunnel/source-import/browser/network action occurs and it does not constitute host acceptance or start authorization; see `UNIFIED_GATEWAY_ACCEPTANCE.md`.
- **Batch U10 implemented locally:** a read-only deterministic verifier compares a contract-valid, still-blocked U9 record with a validated local runtime profile and fixed route manifest. It rejects enabled external access, binding drift, malformed/oversized/symlink preparation input and can return only a blocked/non-accepted result; it does not access source/release/evidence artifacts, host, Caddy, services, browser, certificates, tunnel, deployment or external network; see `UNIFIED_GATEWAY_ACCEPTANCE.md`.
- **Batch U11 implemented locally:** a deterministic, read-only Unified Work topology projection validates a proposal-only plan and derives stable dependency layers plus a canonical plan digest. Its output is explicitly not scheduled: queue/worker assignment are not created, execution is disabled and source access is not granted. It has no database/API/queue/worker/lifecycle/source/shell/Kanbo/GitHub/release/deploy/delivery action; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U12 implemented locally:** a deterministic, deny-by-default registry validates bounded agent ID/role/declaration metadata, rejects unsafe/unknown capabilities, and reports every agent/scheduler/queue/worker state as inactive. It has no agent process, assignment, source/shell/test/network action, mutation, delivery or deployment capability; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U13 implemented locally:** a static proposal-only preview validates U11/U12 inputs and reports bounded capacity, retry/timeout and arithmetic per-task budget envelope. It cannot reserve quota/budget, enqueue, assign, invoke a model/worker, access source, run a shell/test, mutate state or dispatch externally; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U14 implemented locally:** immutable runtime-task controls persist one package of a recorded approved plan with exact digest binding, RBAC and audit. Every stored state remains not-enqueued/not-admitted/disabled; it has no scheduler, queue backend, worker, assignment, source/model/shell/test action or external dispatch; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U15 implemented locally:** a pure deterministic model validates U14 records and future queue/assignment/heartbeat/timeout/retry/cancel/dead-letter order, while refusing to apply every transition. It has no endpoint, persistence mutation, scheduler, queue backend, worker, source/model/shell/test action or external dispatch; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U16 implemented locally:** an RBAC-scoped GET adapter reads one immutable U7 plan only, revalidates its canonical digest and produces a deterministic structural metadata projection. It receives no plan body, exposes no opaque refs/approval identity, writes neither plan nor audit, generates no proposal/review decision, and has no model/source/shell/test/queue/worker/lifecycle/external action; see `UNIFIED_OPERATING_MODEL.md`.
- **Batch U17 implemented locally:** a time-bounded, auditable request/decision registry binds only exact future-risk labels to U14 non-enqueued tasks. A distinct Owner/Admin/Super Admin may resolve a request before its 5–60 minute expiry, but every outcome remains `not_authorized` and leaves task/runtime state unchanged; no queue, scheduler, worker, source/model/shell/test action or external dispatch exists; see `UNIFIED_OPERATING_MODEL.md`.
**Exit:** test runs demonstrate deterministic transitions, idempotent jobs, audit evidence.

## Phase 4 — Realtime event pipeline
- **P4.1 implemented locally:** a distinct `control.*` schema and durable local-only ledger bind safe human-authenticated
  metadata events to existing U14 task identities. Event-id/digest deduplication, contiguous per-run sequence,
  one latest checkpoint/cursor, redacted audit and bounded HTTP replay are atomic; see
  [`P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md`](P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md). It does not wire worker-event-v1,
  Kanbo transport, queue, worker, source/model/shell/test, external dispatch or WebSocket.
- **P4.2 local design slice:** commit `183cf0b` adds a strict blocked-only future `/ws` transport contract that
  binds P4.1 cursor/RBAC/privacy boundaries, but fixes credential/session and exact-origin source to
  `not_selected`, Owner approval/evidence to unrecorded/uncollected, and route/listener/connection/fanout to
  disabled. It registers no route and does not authorize a connection; see
  [`P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md`](P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md).
- **P4.3 local design slice:** commit `707480d` adds a strict blocked-only verification matrix for P4.1/P4.2
  snapshot/cursor/resume/gap/duplicate/order/privacy/isolation/reconnect/backpressure/host-load requirements.
  It permits only synthetic safe metadata labels; every scenario/evidence/measurement remains unexecuted, and no
  fixture runner, socket, load generator or target-hardware measurement exists; see
  [`P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md`](P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md).
- Actual WebSocket authorization, selected credential/session/origin policy, snapshot/reconnect subscription
  semantics implementation, gateway/host/browser acceptance, target-hardware/load scope and any measured P4.3
  result remain separately authorized external work.
**Exit:** deliberate duplicate/out-of-order/reconnect events do not corrupt authoritative UI state after P4.2/P4.3 exist.

## Phase 5 — Dashboard & task board
- **P5.1 persisted-only sub-slice completed locally (`0e52a17`):** `GET .../control-events/board` lists a
  project-scoped, bounded page of P4.1 checkpoint metadata. It is HTTP-only/RBAC-scoped, says live progress and
  WebSocket are unavailable, and the dashboard loads it only after a visible project is selected. Empty means no
  persisted checkpoint, not idle/no work; no raw event/actor/document/approval outcome or mutation is exposed.
- **P5.2 persisted-board fixture sub-slice completed locally (`0d8fecb`):** operators manually move through that
  fixed 25-row read model with safe `offset` values; next/previous comes from the current scoped total, not a cursor
  or polling loop. Search and `open`/`closed` marker selection stay local to the already downloaded safe page; the
  browser sends no new filter query. The panel also has bounded Thai/English labels plus semantic keyboard/focus and
  responsive table fixtures, not a full dashboard locale or browser/accessibility acceptance result.
- **Post-P5.2 extension-admission D slice completed locally:** a strict `dashboard-read-model-admission` schema and
  pure validator bind the P5 persisted-only/no-live boundary while every campus/tenant aggregate, worker/task
  inspector, activity/log timeline, remote search/alerts, roles/assignment view and approval console remains blocked.
  No authoritative persisted source/materialization, scope-RBAC/non-disclosure refusal, safe projection/privacy,
  query/freshness semantics, implementation, evidence or Owner/Admin approval is selected; no route, migration,
  UI, poller/subscription, WebSocket, worker/runtime or dispatch exists.
- **P5.3 demo/E2E-admission D preparation completed locally:** `dashboard-demo-e2e-admission` binds the current
  P5 no-live boundary and the blocked extension-admission state. Persisted event/approval model, pilot scope/repo,
  retention, demo label/copy and workflow remain unselected; demo/UI/synthetic fixture/test data remain not-created,
  browser E2E is not run and runner/browser automation is disabled. A demo-to-live substitution is forbidden,
  refusal/unavailability cannot look like demo success, and no route, migration/materialization, UI, poller,
  subscription, WebSocket, worker/runtime or dispatch exists.
- Campus/project cards, status, alerts, worker inspector, Kanban, activity timeline, remote search/filter and roles
  remain separate work: no panel may fabricate task execution, worker activity, approval decision or a live stream
  from P4.2/P4.3 designs. Demo mode, if later authorized, must be visibly labeled and cannot masquerade as live.
**Exit:** an approved real persisted event/approval model and pilot, then authorized E2E tests for onboarding, task
filtering, approval and audit readout; these local D preparations are not that exit evidence.

## Phase 6 — Virtual Office 2.5D
- **P6.1 scene-architecture-admission D preparation completed locally:**
  `virtual-office-scene-architecture-admission` binds the contract-only `/office` route and P6.2 blocked state.
  Canonical frontend source/provenance/revision/license, asset/derivative permission, build/base-path/network
  policy, scene/isometric/input architecture, evidence, and Owner/Admin approval remain unselected. No source is
  imported, Phaser/dependency installed, asset copied/generated, scene/layout/UI/route built, browser run, or
  runtime created.
- **P6.2 office-projection-admission D preparation completed locally:** `virtual-office-projection-admission`
  binds the P4/P5 no-live boundary and fixes P4.1 local control data plus P4.2/P4.3 designs as non-authoritative
  for office state. Persisted worker/task authority, ordered input/linkage, safe visual projection, mapping,
  stale/unavailable behavior, RBAC/privacy/refusal, frontend source/assets, evidence, and Owner/Admin approval
  remain unselected. No reducer, Phaser scene, isometric layout, sprite/asset, UI, route, browser or runtime
  exists; activity inference and demo-to-live substitution are forbidden.
- Phaser Scene architecture, isometric room, zones, workers, sprite animations.
- Event-to-animation state reducer, navigation waypoints, camera controls.
- Click worker opens details, switch project, animations reflect real task states.
- Accessibility fallback: static board, keyboard navigation and reduced motion.
**Exit:** an approved persisted state/mapping/source/asset scope, then scenario coverage for every task state
plus performance budget and keyboard QA; these local D preparations are not that evidence.

## Phase 7 — Hybrid AI, Skills and Memory
- Model router and adapters to local/cloud based on capability, cost and policy.
- Budget enforcement, automatic fallback, retries and model health probes.
- Skill loader/registry with versioning; approved per-project memory; proven solution patterns.
- Connector policy for Cline/Codex/Copilot; if instrumentation unsupported, mark run unobservable.
**Exit:** test with unavailable model, permission denied, insufficient budget, memory isolation.

## Phase 8 — Git, coding, testing and QA automation
- Isolated worktrees/branches; commands executed in sandbox with least privilege.
- Code generation behind explicit task scopes; PR/patch output and merge queue.
- CI quality gates: lint/typecheck/unit/integration/e2e/secret scan.
- Bounded diagnosis→fix→retest loop; rollback capability.
**Exit:** no concurrent write collision, tests verifiable, failure path leaves repo recoverable.

## Phase 9 — Monitoring, cost, replay, notifications
- Log/trace/metric dashboards, task timeline replay, model usage and spend ledger.
- LINE/Telegram notifications via secure adapter if configured; limits/rate controls.
- Operational alerts, budget alarm, inactivity/worker crash alarm.
**Exit:** each alert and cost trace maps to a run/task; replay matches event history.

## Phase 10 — Hardening, rollout and reusable installer
- Pen-test checklist, RBAC matrix, restore drill, performance, reliability tests.
- Installer for reuse in new projects, config migrations, skills update/rollback.
- Pilot on one sample repo, then migrate to real VVA/PDA/Trading only after owner approves.
**Exit:** UAT signoff, operator guide, versioned release, rollback procedures.

## Work method per phase
1. DISCOVER: read existing code, do not overwrite.
2. PLAN: write tasks, dependencies, impacted files, risks and explicit tests.
3. IMPLEMENT: smallest coherent changes with project-scoped worktree.
4. VALIDATE: run checks, preserve logs/artifacts.
5. REVIEW: independent correctness/security review.
6. REPORT: changes, commands, results, caveats and next phase.
7. STOP if blocked, permission denied, destructive action requires approval, or retries exhausted.

## Priority
MVP phases 0-6; operational quality phases 7-10. Real autonomous code editing is not enabled until policy controls and tests exist.
