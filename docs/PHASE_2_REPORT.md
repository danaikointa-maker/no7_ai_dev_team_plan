# Phase 2 — Identity and Project Registry Foundation

**Target:** hybrid/Proxmox; run the development stack in a dedicated Linux VM, not on the Proxmox hypervisor host.
**Status:** Phase 2 foundation implemented and locally tested; Phase 2 exit criteria **not met**.
**Scope:** safe project-level registry and authorization primitives. No repository is cloned, no worker runs, and no production resource is touched.

## Delivered

- PostgreSQL data model and initial Alembic migration for `users`, `projects`, `project_memberships`, and `audit_logs`, including foreign keys, unique constraints, role/status checks and indexes.
- Generic OIDC RS256 bearer-token verification configured by HTTPS issuer, audience and JWKS URL. Tokens require signature, issuer, audience, expiry, issued-at and subject checks; multi-audience `azp` is checked; user is resolved by exact OIDC `sub` and must already be provisioned/active.
- Project API: create/list/get/update; add/list/remove members; roles owner/developer/reviewer/viewer; only owner/super-admin can change project details or membership; viewers do not get member email lists; inaccessible projects return 404; final active owner cannot be removed.
- Project mutations write audit rows in the same DB transaction. Mutating member operations lock the project row to serialize owner-count changes.
- Repository URL input accepts HTTPS only and rejects credentials, query and fragment; URL is stored only and is never fetched/cloned.
- Operator-only provisioning CLI creates regular accounts by default; `--super-admin` is explicit. It requires configured HTTPS OIDC and DB and never accepts or prints bearer tokens.
- Compose now applies Alembic migration before API startup; optional OIDC settings are environment-only. Dashboard displays whether OIDC verification is configured.

## Validation executed

| Check | Result |
|---|---|
| Ruff lint/format | Passed |
| pytest | Passed: 15 tests, including OIDC signature/issuer/audience, project isolation, RBAC, membership/audit, owner protection and provisioning rules (SQLite async integration DB) |
| Alembic PostgreSQL offline migration generation | Passed; generated SQL successfully with a disposable test-only environment value |
| `npm ci --workspace @no7/dashboard` / `npm audit` | Passed; 0 reported vulnerabilities |
| Dashboard TypeScript/Vite build | Passed |
| YAML parse for Compose / CI and JSON Schema parse | Passed |
| `git diff --check` | Passed before final staging |
| PostgreSQL/Compose live migration and DB concurrency checks | Not run: Docker/PostgreSQL unavailable in sandbox |
| Real OIDC provider, browser sign-in, Proxmox VM and Windows bridge | Not run: no provider/host details or credentials were supplied |

## Security properties and boundaries

- If OIDC is missing or malformed, project APIs fail closed with 503; missing bearer token is 401, invalid token is 401, and unprovisioned/disabled subject is denied.
- Auth accepts RS256 only and HTTPS issuer/JWKS endpoints; provider values are configuration, never checked into Git.
- No password auth, browser login/callback/session, refresh token storage, automatic user registration or service-agent identity exists yet.
- User provisioning is an out-of-band operator action. Keep database credentials in the Proxmox VM secret store; use `--super-admin` only for a specifically approved operator and record provisioning in the VM/operator audit process.
- Project membership is the current isolation boundary. A tenant/workspace table and tenant-level policies remain future work; do not describe this as a fully tenant-isolated platform yet.
- Repository URLs are metadata only; no SSRF-capable fetch, git clone, local path mount or worker bridge is implemented.
- Compose has no TLS/reverse proxy and only binds app ports to guest loopback. Do not expose it to LAN/WAN before deployment security design.

## Blockers / next steps

1. Select the real OIDC provider and client audience; configure issuer and JWKS URLs in the Linux VM environment.
2. Run the Compose stack and Alembic migration against PostgreSQL 16 on the dedicated Proxmox VM; verify health, rollback, backup and restore.
3. Implement the browser OIDC sign-in/callback/session flow only after provider and redirect-origin requirements are approved; keep dashboard API calls same-origin.
4. Decide tenant/workspace model, membership invitations/provisioning workflow, audit retention, and role lifecycle.
5. Add PostgreSQL integration and concurrency tests (including simultaneous last-owner removal), auth rate limits and security review before connecting Windows/VS Code.
6. Add read-only repository inspection and onboarding manifest after the user selects an approved pilot repository/path.

**Next safe loop:** validate migrations/Compose on the Proxmox Linux VM; then configure the approved IdP and test a provisioned user end-to-end. Keep shell/agent execution and production deployment disabled until subsequent phases pass their gates.
