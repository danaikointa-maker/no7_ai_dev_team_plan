# No7 AI Officer Team — Phase A Cross-Project Integration

## Implemented boundary

Phase A adds a signed, schema-validated, idempotent **projection-only** receiver for Kanbo work state. It preserves the existing internal `config/event-schema.json` worker-event-v1 contract. The new cross-project transport uses its own source-controlled `config/cross-project-event-envelope.schema.json` and `no7_api.cross_project` event registry. P4.1's separate local `config/local-control-event-envelope.schema.json` is a human-authenticated U14 control-plane ledger, not a Kanbo producer/consumer route and not a broadened Phase A authorization boundary.

The integration does not enable or imply:

- model or agent execution
- tools, MCP, shell commands, Docker/WSL2, source mounts, source checkout, test execution, or source writes
- GitHub operations, patches, pull requests, merges, or deployments
- unauthenticated browser access to the No7 projection

`/api/v1/status` continues to report `agent_execution: disabled` and `production_deployment: disabled`.

## Security model

1. The No7 project Owner creates a `kanbo_project_links` allow-list record through the OIDC/RBAC-protected No7 endpoint.
2. Kanbo Owner/Admin records the same No7 tenant/project UUIDs in Kanbo. This alone does not deliver data.
3. A separately configured Kanbo service manually sends a raw envelope with `x-no7-key-id`, `x-no7-timestamp`, and HS256 base64url `x-no7-signature` headers.
4. No7 fails closed unless `NO7_CROSS_PROJECT_EVENTS_ENABLED=true` and a long server-side HMAC secret is configured. It accepts no OIDC, body token, default key, or unsigned fallback for this machine-to-machine endpoint.
5. No7 validates timestamp skew, raw-body signature, JSON Schema, typed envelope, event-specific payload registry, existing link, event-id uniqueness, and a run cursor when `run_id` is used.

The receiver stores only safe structural work state: Kanbo IDs, task key, column, priority, points, assignee IDs, event timestamps, and bounded plan count. It rejects free-text task data, source paths/content, secrets, credentials, file references, arbitrary payload keys, and unknown event types.

## API surface

| Route | Auth | Purpose |
|---|---|---|
| `POST /api/v1/integrations/kanbo/links` | No7 Project Owner/Super Admin | Explicitly allow-list one Kanbo workspace/project for a No7 project. |
| `POST /api/v1/integrations/events` | HMAC service-to-service | Receive one signed Kanbo projection event. Disabled unless explicitly configured. |
| `GET /api/v1/integrations/kanbo/projects/{project_id}/projection` | No7 project RBAC | Read a derived, non-authoritative safe snapshot. |
| `GET /api/v1/integrations/kanbo/projects/{project_id}/events` | No7 project RBAC | Read bounded safe event history for diagnostics/replay. |

The projection API is not an authorization channel. A Lamplark adapter must consume it through an approved backend/session boundary and must represent loss of freshness or connectivity truthfully.

## Persistence and replay

- `cross_project_events.id` is the producer event UUID and global idempotency key.
- An exact duplicate returns `duplicate` without replaying project/task projection updates.
- Ordered future run events may include `run_id` and monotonically increasing `sequence`; lower/equal values are rejected with `409 stale_cross_project_sequence`.
- A later retry with an older `occurred_at` remains in the audit event log but cannot move a task or project projection backward.
- Every accepted event emits an `integration.kanbo_event_received` audit record without a human actor. No secrets or raw payload bodies are written to logs.

## Configuration names only

- `NO7_CROSS_PROJECT_EVENTS_ENABLED`
- `NO7_CROSS_PROJECT_KANBO_KEY_ID` (defaults to `kanbo-v1`)
- `NO7_CROSS_PROJECT_KANBO_HMAC_SECRET`
- `NO7_CROSS_PROJECT_MAX_CLOCK_SKEW_SECONDS`

Never place the HMAC secret in source code, Drive documents, a browser bundle, or client-side configuration. Test-only placeholder strings are confined to local disposable test fixtures and must never be deployed.

## Verification and deployment boundary

This repository contains the Phase A implementation, but no receiver is enabled or deployed merely because this code exists. Focused verification is intentionally local and disposable:

- schema, typed payload, signing, and receiver-state tests;
- the authoritative FastAPI app backed by a fresh SQLite file that exercises owner link creation, HMAC ingestion, duplicate replay, stale sequence rejection, malformed/free-text payload rejection, projection reads, and viewer-vs-outsider RBAC;
- additive migration upgrade/downgrade against a fresh SQLite file; and
- offline PostgreSQL DDL compilation for the migration's UUID/timestamptz syntax.

The SQLite harness does not establish PostgreSQL production compatibility, execute the migration against an operator database, enable transport, invoke a worker/model, or deliver a Kanbo event. A real disposable PostgreSQL migration and manually enabled end-to-end delivery remain separate reviewed operations after Kanbo and No7 owners approve the contract and security configuration.
