# No7 AI Dev Team V2 — Master Blueprint

## 1. Product Vision
แพลตฟอร์มบริหารการพัฒนาซอฟต์แวร์ด้วย AI Worker แบบหลายโปรเจกต์ ทำงานจาก VS Code โดยใช้ Orchestrator จัดงาน เลือกโมเดล เรียกเครื่องมือ ทดสอบ ตรวจความปลอดภัย อนุมัติก่อนเปลี่ยนแปลงที่เสี่ยง และแสดงเหตุการณ์จริงในเกมออฟฟิศแบบ Isometric 2.5D.

## 2. Operating principles
1. Backend เป็น single source of truth; Virtual Office ไม่ใช่ Agent Runtime.
2. ทุกงานมี project_id, task_id, run_id, agent_id, correlation_id.
3. Agent มีเฉพาะสิทธิ์ขั้นต่ำที่จำเป็น; reviewer อ่านอย่างเดียว.
4. Parallel เฉพาะงานอิสระ; ใช้ isolated worktrees และ merge queue.
5. ทุก action ที่กระทบ production, secret, database, delete, network egress ต้องมี policy และ approval.
6. Demo/simulation ไม่ปน Live; stale/unreachable ต้องชัดเจน.
7. Event แบบ at-least-once ต้อง deduplicate โดย event_id; ordering แยกต่อ run; snapshots/reconciliation.
8. Model router มี budget, timeout, rate limit, fallback, quota และ retry bounded.
9. Knowledge promotion จาก project ไป global ต้อง review และ remove secrets.
10. ทุกผลสำเร็จต้องมีหลักฐานตรวจสอบได้ (test result, PR, commit, artifact).

## 3. Architecture
- **Presentation:** React/TypeScript, Tailwind, Phaser, Kanban, Inspector, Logs, Reports, Settings.
- **Gateway:** Authentication, RBAC, workspace/project scoping, API/WebSocket authorization.
- **Orchestrator:** Project registry, planner, dependency graph, allocator, queue scheduler, policy engine, approvals, execution state machine.
- **Workers:** Per-agent worktree/container/process sandbox, model adapters, MCP adapters, sandboxed shell, test runner.
- **Events:** Collector -> Redis Streams -> processor -> PostgreSQL event history -> WebSocket fanout; replay from history.
- **Data:** PostgreSQL, Redis Streams, filesystem/object storage for immutable artifacts; pgvector optional after measuring retrieval benefit.
- **Observability:** structured logs, metrics, traces, audit history, cost ledger and dead-letter queue.

## 4. Suggested monorepo
```
no7-ai-team/
  apps/
    dashboard/                 # React + Phaser
    api/                       # FastAPI, auth, REST, websocket
  services/
    orchestrator/              # DAG scheduler and policy engine
    worker-runtime/            # queued jobs, sandbox execution
    event-ingestor/            # event processing, snapshots
    model-gateway/             # model adapters, budgets, fallback
  packages/
    contracts/                 # JSON Schema / OpenAPI / TypeScript types
    ui/                        # design system
    office-engine/             # Phaser scenes, sprites, animations
    skills/                    # reusable skills
    adapters/                  # vscode/copilot/cline/codex/mcp adapters
  infra/
    compose.yaml
    migrations/
    monitoring/
  config/
    team.yaml
    projects.yaml
    models.yaml
    policy.yaml
  .github/agents/
  .agents/skills/
  docs/
  tests/
  scripts/
```

## 5. Main features and screens
- Campus: project grid, status, active workers, alerts, capacity, cost.
- Project Office: 2.5D room, pathfinding, workstation zones, meeting area, QA bench, release gate.
- Worker Inspector: current task, run_id, role, model, elapsed time, logs, tests, outputs, permissions, history.
- Task Board: backlog/planning/ready/running/review/testing/blocked/completed/failed/cancelled.
- Workflow DAG: dependencies, retry count, resource locks, merge queue.
- Skills Library: version, compatibility, approval and rollback.
- Memory Explorer: global/project/task, provenance, evidence, TTL, sensitivity.
- Cost & Resource Center: model token/cost by task and project, worker queue depth, latency and capacity.
- Security Center: approvals, RBAC, audit, secrets events, policy violations.
- Replay: timeline from stored events; scrub/speed/mute; clearly marked historical.
- Settings: projects, connectors, model backends, theme, accessibility, retention.

## 6. Roles
- Super Admin: platform/global policy and connectors.
- Project Owner: repository onboarding, budget, approval, membership.
- Developer: start tasks, read allowed logs, request approvals.
- Reviewer: PR review, security and test evidence.
- Viewer: read-only dashboard.
- Service Agent: short-lived scoped credentials; no human role inheritance.

## 7. Worker lifecycle
`registered -> idle -> queued -> assigned -> planning -> running -> reviewing -> testing -> completed`
Alternate: `waiting_approval`, `blocked`, `retrying`, `failed`, `cancelled`, `offline`.
Use authoritative task state separate from visual animation state. Agent state changes are persisted before fanout. Heartbeats 10–30s configurable; consider stale after 2–3 missed beats, not instant offline.

## 8. Virtual Office simulation contract
Event-to-animation mappings:
- queued: walk to task board
- planning: meeting room / whiteboard
- coding: workstation typing
- reviewing: review desk
- testing: QA lab
- debugging: diagnostics desk + bug glyph
- waiting_approval: pause + approval icon
- blocked: attention icon + stop
- completed: short celebration + return idle
- failed: error icon + task card
- offline: greyed worker / unavailable icon
Use interpolated paths, weighted transitions, 4-direction sprite frames; prefer 2D sprites in isometric layout for browser performance. For reduced motion: show static worker markers. Collision avoidance optional after MVP. Do not imply continuous model activity during idle animation.

## 9. Minimal REST endpoints (proposed)
- GET /api/v1/projects; POST /api/v1/projects
- GET /api/v1/projects/{id}/status
- GET /api/v1/projects/{id}/workers
- GET/POST /api/v1/projects/{id}/tasks
- GET /api/v1/tasks/{task_id}; POST /api/v1/tasks/{task_id}/approve
- POST /api/v1/tasks/{task_id}/cancel
- GET /api/v1/tasks/{task_id}/events?cursor=...
- GET /api/v1/runs/{run_id}/logs (redacted)
- GET /api/v1/skills; GET /api/v1/costs?project_id=...
- WS /api/v1/stream?project_id=... (auth required; snapshot then sequenced events)
All mutations: idempotency key and RBAC check, audit log, CSRF/Origin checks if cookie auth.

## 10. Event schema
See `config/event-schema.json` for initial JSON Schema. Envelope: event_id, event_type, schema_version, project_id, task_id, run_id, agent_id, seq, occurred_at, recorded_at, correlation_id, payload. Store UTC times and server-side ordering; never assume clients have correct clock.

## 11. Data model
Tables: users, memberships, projects, repositories, agent_definitions, worker_instances, model_backends, tasks, task_dependencies, runs, events, run_snapshots, approvals, artifacts, worktrees, skills, project_skill_installations, memories, memory_provenance, budgets, usage_ledger, audit_logs, notifications, connector_configs.
Key constraints: tenant/project foreign keys, unique event_id, unique (run_id,seq) where guaranteed, approval TTL and who approved, asset ownership, cascades reviewed individually.

## 12. Multi-project onboarding
- Register project path/repository, branch and allowed scope.
- Detect framework/language, test/build commands, config without reading secrets into model.
- Create project manifest `.no7/project.yaml` and AGENTS.md bootstrap instructions.
- Validate repo and workspace, create branch/worktree per run.
- Register per-project skills and resource limits.
- Run read-only health checks and produce onboarding report.
- Support repo relocation via environment variable and registry, no hardcoded drive letters.

## 13. Deployment modes
- **Local MVP:** One machine Docker Compose for API/Postgres/Redis/dashboard, workers via a local bridge sandbox; use VS Code on Windows.
- **Hybrid:** No7 AI Server for model gateway/queue and Windows VS Code for source edits; use mTLS or equivalent secure tunnel, project-scoped tokens.
- **Scale:** Multiple worker nodes, execution quotas, dedicated runners; backups and monitoring.
Windows-specific: do not give the container blanket access to all host drives; only allow explicitly mounted worktrees.

## 14. UX/UI design
Premium futuristic command center with readable contrast; dark/light themes, Thai/English localization, responsive desktop/mobile, accessible keyboard interactions. Office View and Data View must show the same state. No excessive particles or GPU-dependent effects; FPS target ~30 on typical hardware, user-adjustable quality and reduced motion.

## 15. Non-functional requirements / targets (targets, not guaranteed outcomes)
- Dashboard initial load under 3s on target LAN for normal datasets.
- Event to UI p95 under 2s on local network at MVP test load.
- 100% authorization tests for protected endpoints.
- Recover after WebSocket reconnect with snapshot + event cursor.
- Zero secrets in streamed events and client logs in automated tests.
- Automated smoke test across Windows + Linux environments.
- Controlled error budget and bounded retries; no infinite self-heal loops.
- Backup/restore drill before production-like deployment.
