# Unified Command Center V3
This document supersedes conflicting topology and deployment proposals for the Kanbo integration; existing security requirements remain mandatory.
## Environments
- DEV: Windows notebook, local HTTPS https://localhost:8080, optional protected public hostname officer-dev.youridea168.com, dedicated tunnel no7-officer-dev.
- PROD: VM100 Ubuntu, permanent hostname officer.youridea168.com, independent tunnel no7-officer-main.
- Native runtimes; Docker is optional. Proposed loopback ports: gateway 8080, Kanbo 3000, Lamplark 3001, FastAPI 8000. Check conflicts before assigning.
- Kanbo owns primary navigation; Lamplark is integrated under /office; existing FastAPI remains authoritative under /api/v1. Preserve OIDC/RBAC, tenant isolation and audit. Use relative browser URLs.
- Separate database roles/databases, Redis credentials/queues, OIDC clients, runtime secrets and backups. DEV can use isolated VM100 resources over authenticated private connectivity. Never share PROD write credentials.
- Production must not depend on the notebook. No separate public staging hostname; validate release privately on VM100.
## Ordered gates
1. Read-only preflight: run scripts/check-unified-environment.ps1 on Windows. Inspect actual template manifests, licenses and source before installing. Record baseline tests and backup dirty local work.
2. Native local startup: establish independent builds; integrate shared navigation and state without modifying original resources. Keep purchased code and derivatives out of public repositories; use authorized private storage/deployment only.
3. Integration: implement real persistent tasks and agent events, authenticated APIs and QA; do not claim mock activity as real. Preserve existing tests.
4. Gateway: local trusted HTTPS; production builds only for external access. Configure Cloudflare Access and origin certificate verification; do not publish before security gates. Use separate tunnel credentials and exact allowed hosts/redirects. Do not expose database, Redis or MCP.
5. Release: verify VM100 capacity and existing services, backup, deploy privately, test and obtain production approval. Verify production with notebook offline and test rollback.
6. Retire DEV: after explicit acceptance and data migration verification, remove only DEV public route/DNS and revoke dedicated DEV tunnel credentials. Preserve local source and development capability; never stop unrelated tunnels. Archive DEV data as appropriate.
## Current status
Planning and preflight script only. No template code accessed, integrated, installed, or deployed. No Cloudflare settings changed. Existing public repository must not receive purchased source or derivatives without license authorization.
