# Phase-by-phase Plan for VS Code AI Builder

> Do not attempt all phases as one uncontrolled code modification. Each phase is a bounded PR/change with acceptance tests and review.

## Phase 0 — Discovery, baseline and risk inventory
- Detect OS, toolchain, repo state, existing services, ports, models, existing MCPs.
- Inventory user projects and paths without modifying source.
- Identify runtime limits (Windows local vs Proxmox remote; CPU only possible).
- Choose FastAPI for orchestration; document integration with other project stacks.
- Draft ADRs, threat model, baseline test plan, database schema.
**Exit:** architecture signoff, baseline commands reproducible, no source modified.

## Phase 1 — Monorepo and reproducible runtime
- Workspace, TypeScript, Python env, lint, formatter, unit test, Compose dev services, env example, migrations.
- GitHub workflow for lint/test, README, development scripts, health checks.
- Avoid embedding credentials in config; create secret injection placeholders.
**Exit:** `docker compose up` (where supported) launches health endpoints; CI smoke passes.

## Phase 2 — API, identity, project registry
- Login/auth sessions or OAuth, RBAC, project/tenant isolation, audit logs.
- Project register/update, repository validation, ownership and read-only inspect.
- DB migrations, REST OpenAPI, contract tests.
**Exit:** unauthorized/cross-project access is rejected; onboarding test passes.

## Phase 3 — Orchestration MVP
- Task DAG, state machine, budget and queue controls, agents registry, dependencies.
- Worker task assignment, heartbeats, cancellation, retries max 3, timeouts, dead letters.
- First safe adapter implementing read-only plan/review; shell actions policy-gated.
- Human approval for risky operations.
**Exit:** test runs demonstrate deterministic transitions, idempotent jobs, audit evidence.

## Phase 4 — Realtime event pipeline
- Define event schema/types, atomic event persistence, stream processing.
- WebSocket authorization, replay cursors, snapshots, reconnect, deduplication.
- Load test, disconnected client test, privacy filtering.
**Exit:** deliberate duplicate/out-of-order events do not corrupt UI state.

## Phase 5 — Dashboard & task board
- Campus, project cards, status, alerts, worker inspector, Kanban and activity timeline.
- Search/filter, pagination, roles and language, responsive theme.
- Demo mode explicitly labeled and seeded with fake data.
**Exit:** E2E tests for onboarding, task filtering, approval, audit readout.

## Phase 6 — Virtual Office 2.5D
- Phaser Scene architecture, isometric room, zones, workers, sprite animations.
- Event-to-animation state reducer, navigation waypoints, camera controls.
- Click worker opens details, switch project, animations reflect real task states.
- Accessibility fallback: static board, keyboard navigation and reduced motion.
**Exit:** scenario coverage for every task state; performance budget and keyboard QA pass.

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
