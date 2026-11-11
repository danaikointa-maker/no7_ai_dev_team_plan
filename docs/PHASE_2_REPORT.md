# Phase 2 — Identity and Project Registry Foundation

**Target:** hybrid/Proxmox; run the development stack in a dedicated Linux VM, not on the Proxmox hypervisor host.
**Status:** Phase 2 foundation implemented and locally tested; Phase 2 exit criteria **not met**.
**Scope:** safe project-level registry and authorization primitives. No repository is cloned, no worker runs, and no production resource is touched.

## Delivered

- Migration `20261110_03` adds composite `audit_logs` indexes `(tenant_id, created_at, id)` and `(project_id, created_at, id)` matching the audit readouts, with a reversible downgrade.
- PostgreSQL data model and Alembic migrations for `users`, `tenants`, `tenant_memberships`, `projects`, `project_memberships`, and `audit_logs`, including foreign keys, composite tenant/project/user constraints, unique constraints, role/status checks and indexes. The tenant migration backfills each existing project into a separate legacy tenant and carries forward its members.
- Generic OIDC RS256 bearer-token verification configured by HTTPS issuer, audience and JWKS URL. Tokens require signature, issuer, audience, expiry, issued-at and subject checks; multi-audience `azp` is checked; user is resolved by exact OIDC `sub` and must already be provisioned/active.
- `GET /api/v1/me` returns only the caller's own id, email, display name, global role and active flag (no OIDC subject, no tokens) so a future dashboard can render identity without extra lookups; it requires a provisioned, active subject like every other protected route.
- Membership role changes: `PATCH /api/v1/tenants/{tenant_id}/members/{member_id}` (owner/super-admin only; the tenant owner must be replaced via transfer-owner) and `PATCH /api/v1/projects/{project_id}/members/{member_id}` (project owner/super-admin only, with last-active-owner protection). Both audit `previous_role` and the new role, and are no-ops when the role is unchanged.
- Project API: create/list/get/update; add/list/remove members; roles owner/developer/reviewer/viewer; only owner/super-admin can change project details or membership; viewers do not get member email lists; inaccessible projects return 404; final active owner cannot be removed.
- Audit details pass through `sanitize_audit_details` before they are persisted: keys that look like tokens/secrets/passwords/credentials/cookies/sessions are dropped at any depth, strings are capped at 200 characters, lists at 50 items and nesting at 3 levels, and details over 4 KiB collapse to `{"truncated": true, "keys": [...]}`. Since audit rows are readable through the audit endpoints, this is a guardrail against secret leakage as well as unbounded rows.
- Project and tenant mutations write audit rows in the same DB transaction. Mutating membership operations lock the project or tenant row to serialize owner-count changes/transfers.
- Tenant API supports create/list/get/update, tenant member management and explicit owner transfer.
- `GET /api/v1/tenants/{tenant_id}/audit` exposes the tenant's audit trail (tenant and project events) to owners/admins and global super-admins only, with bounded pagination and stable ordering; plain members receive 403 and non-members 404. `GET /api/v1/projects/{project_id}/audit` provides the same scoped, paginated readout for a single project and is limited to project owners and global super-admins. Audit rows contain actor, action, resource and already-recorded details, never bearer tokens or secret values. Tenant roles are owner/admin/member; owners and global super-admins can transfer ownership, tenant admins cannot grant peer admin, and an active owner cannot be removed before transfer.
- Project membership requires active tenant membership. Removing a tenant member deactivates their active project memberships and audits the number revoked; re-adding them does not restore project access automatically. Project writes lock the tenant row to serialize against revocation, including project creation; this favors authorization correctness over write concurrency within a single tenant. Tenant/project boundaries are enforced in service queries and composite database foreign keys.
- Repository URL input accepts HTTPS only and rejects credentials, query and fragment; URL is stored only and is never fetched/cloned.
- Project, tenant, project-member and tenant-member collections are paginated: `limit` (default 100, maximum 200) and `offset` are validated, ordering is stable on a unique tiebreak field, and unbounded scans are not possible; out-of-range values are rejected with 422.
- Operator-only provisioning CLI creates regular accounts by default; `--super-admin` is explicit. It requires configured HTTPS OIDC and DB, preserves the exact OIDC `sub` (rejecting surrounding whitespace), and never accepts or prints bearer tokens. Email input is normalized and validated (single `@`, non-empty local/domain, no empty domain labels, no whitespace); display names are trimmed, limited to the 160-character column width and rejected if they contain control characters.
- Compose now applies Alembic migration before API startup; optional OIDC settings are environment-only. Dashboard displays whether OIDC verification is configured.

## Validation executed

| Check | Result |
|---|---|
| Ruff lint/format | Passed for API, tests, and the new tenant migration |
| pytest | Passed: 105 tests, 1 skipped; SQLite async integration coverage with foreign-key enforcement includes OIDC verification, project/tenant isolation, RBAC, membership/audit, ownership protection, revocation/reactivation provisioning rules, and bounded collection/member-list pagination |
| Alembic PostgreSQL offline migration generation | Passed for both migrations, including tenant backfill and composite constraints; generated SQL with disposable test-only environment values |
| `npm ci --workspace @no7/dashboard` / `npm audit` | Passed; 0 reported vulnerabilities |
| Dashboard TypeScript/Vite build | Passed |
| YAML parse for Compose / CI and JSON Schema parse | Passed |
| PostgreSQL port configuration | `NO7_DATABASE_PORT` is now a validated setting (1–65535, default 5432) used by the API engine, readiness probe and Alembic URL; tests cover the URL/readiness port and rejection of out-of-range values |
| Onboarding manifest and inspection | Valid example manifest accepted; unsafe settings rejected (shell/deploy allow, non-HTTPS or credentialed repository URLs, absolute/drive/backslash/traversal paths, unknown fields, blank names, over-limit command lists); oversized, missing, non-mapping and symlinked manifests rejected; inspection detects ecosystems and leaves the repository tree unchanged |
| Audit read indexes | Migration `20261110_03` generates both composite indexes in offline SQL, the downgrade drops them, and the model declaration is asserted by a test; the PostgreSQL CI service verifies the indexes exist after `upgrade head` |
| Audit readout | Tenant owners see tenant and project audit rows with actor and details; plain members get 403, non-members and other tenants get 404; pagination bounds and invalid values return 422. Project audit returns only that project's rows for owners/super-admins, with 403 for project members below owner and 404 for other projects | Tenant owners see tenant and project audit rows with actor and details; plain members get 403, non-members and other tenants get 404; pagination bounds and invalid values return 422 |
| Onboarding report/CLI | The read-only report and CLI emit validated manifest data plus detection results, reject a manifest source that resolves outside the repository, and fail with exit code 2 without writing anything |
| Current-user profile | `/api/v1/me` returns exactly id/email/display_name/global_role/is_active, omits `oidc_subject`, carries `no-store`, is 401 without a token and 403 for an unprovisioned subject |
| Audit detail redaction | Sensitive keys are dropped at any depth, long strings/lists/nesting are truncated, oversized details keep only their keys, and a persisted audit row is verified sanitized |
| Membership role changes | Tenant roles promote/demote for owner/super-admin with audit; tenant admins get 403, the owner requires transfer-owner (409), unknown members 404 and invalid roles 422. Project roles change for owners/super-admin, the last active owner cannot be demoted (409), non-owner members get 403 |
| Auth failure throttle | 20 failed token verifications per client address within 60 seconds return 429 `too_many_authentication_failures` with `Retry-After`; success clears the counter, denied-but-known users are not counted, keys are bounded, and the window expires |
| Auth boundary behaviour | HTTP-level tests exercise the real auth dependency: missing/Basic credentials, oversized tokens (verification never invoked), invalid tokens, JWKS outage, unverified email, unprovisioned subject and the accepted provisioned path |
| Provisioning input validation | Malformed emails (missing/duplicate `@`, empty local or domain, empty domain labels, whitespace) and unsafe display names (over-length, control characters) are rejected before any row is written |
| `git diff --check` | Passed before final staging |
| PostgreSQL 16 integration migration/API test | Passed in GitHub Actions against an ephemeral PostgreSQL 16 service: upgrades/backfills legacy project, membership, and audit rows; exercises tenant/project isolation, member revocation, and global super-admin access without fabricating tenant membership; races project creation against tenant-member revocation and confirms access is not restored; races project-owner removals and tenant-owner transfers while confirming one active owner remains; checks foreign-key enforcement and downgrade. Local sandbox has no PostgreSQL/Docker, so the test skips locally. |
| Proxmox Compose deployment, backups, and target-specific checks | Not run: Docker/PostgreSQL unavailable in sandbox; target VM still requires operator-side validation |
| Real OIDC provider, browser sign-in, Proxmox VM and Windows bridge | Not run: no provider/host details or credentials were supplied |

## Security properties and boundaries

- If OIDC is missing or malformed, project APIs fail closed with 503; missing/non-Bearer credentials are 401, invalid or oversized (>8192 characters, rejected before any JWKS work) tokens are 401, JWKS connectivity failure is 503, unverified email or an unprovisioned/disabled subject is 403.
- Onboarding groundwork: `.no7/project.yaml` is validated against `config/project-manifest.schema.json` (strict fields, HTTPS repository URL without credentials, relative non-traversing paths, `shell_default`/`production_deploy` pinned to `deny`, bounded test commands and resource limits) with a 32 KiB file cap and symlink refusal; an example manifest lives in `examples/project-manifest.yaml`.
- Onboarding groundwork: read-only repository inspection reports detected ecosystems (python/node/go/rust markers), Git metadata presence and manifest presence. It never clones, checks out, writes, executes or reads source/secret contents, and tests assert the repository tree is byte-for-byte unchanged afterwards.
- Onboarding groundwork: `build_onboarding_report()` and `scripts/onboard_project.py` combine manifest validation with read-only inspection into a JSON report (`read_only: true`) and refuse a manifest whose resolved source escapes the repository; see `docs/PROJECT_ONBOARDING.md`.
- Request bodies are bounded to 64 KiB before FastAPI parses them, so an oversized JSON or chunked payload is rejected with 413 instead of being buffered; all endpoints accept only small documents.
- Requests are correlated with an `X-Request-ID` response header (inbound values are reused only when they match a strict pattern) and logged through the `no7_api.request` logger as method, path, status, duration and request id. Query strings, headers and bodies are never logged, so tokens cannot leak through the access log; deployments must configure a handler/level for that logger.
- All API responses (health, status, data and error responses) carry `Cache-Control: no-store` plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`, so a cached readiness or identity response cannot mask an outage.
- Auth accepts RS256 only and HTTPS issuer/JWKS endpoints; configuration rejects URL userinfo (including empty userinfo markers), query/fragment, malformed ports, whitespace, and blank or padded audiences. Provider values are configuration, never checked into Git.
- No password auth, browser login/callback/session, refresh token storage, automatic user registration or service-agent identity exists yet.
- User provisioning is an out-of-band operator action. Keep database credentials in the Proxmox VM secret store; use `--super-admin` only for a specifically approved operator and record provisioning in the VM/operator audit process.
- Tenant/workspace is an implemented API/database boundary and is exercised on an ephemeral PostgreSQL 16 CI service, but has not been validated on the Proxmox target VM. Tenant invitations, external identity groups/SCIM, audit retention, and broader platform-level tenant protections remain future work; do not describe the whole platform as production-ready or fully isolated beyond these API paths.
- Repository URLs are metadata only; no SSRF-capable fetch, git clone, local path mount or worker bridge is implemented.
- Compose has no TLS/reverse proxy and only binds app ports to guest loopback. Do not expose it to LAN/WAN before deployment security design.

## Blockers / next steps

1. Select the real OIDC provider and client audience; configure issuer and JWKS URLs in the Linux VM environment.
2. Run the Compose stack and Alembic migration against PostgreSQL 16 on the dedicated Proxmox VM; verify health, rollback, backup and restore.
3. Implement the browser OIDC sign-in/callback/session flow only after provider and redirect-origin requirements are approved; keep dashboard API calls same-origin.
4. Define tenant invitations/provisioning, audit retention, global-admin procedures, and role lifecycle; review these API boundaries with PostgreSQL Row-Level Security as a possible defense-in-depth layer.
5. Replace the single-process auth failure throttle with a shared (Redis-backed) limiter before running more than one API process, agree on proxy/`X-Forwarded-For` handling so the client key is trustworthy, and complete the security review before connecting Windows/VS Code; target-specific tenant/project concurrency still needs validation on the Proxmox VM.
6. Validate onboarding end-to-end against an approved pilot repository/path (D-05): the manifest validator and read-only inspection exist, but no real repository has been onboarded and the untouched-source check has not been run on target hardware.

**Next safe loop:** validate migrations/Compose on the Proxmox Linux VM; then configure the approved IdP and test a provisioned user end-to-end. Keep shell/agent execution and production deployment disabled until subsequent phases pass their gates.
