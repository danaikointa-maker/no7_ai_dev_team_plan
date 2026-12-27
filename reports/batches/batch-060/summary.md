# Batch 060 — contract finding corrections / PARTIAL

2026-12-27; P01 isolated identity proposal scope. Three real prior self-review
findings addressed rather than inventing five tasks. No runtime implementation,
provider install, listener startup, network/DB/worker or production mutation.

1. Token-purpose: current verifier has no explicit access-vs-ID-token purpose
   check; require actual ID-token audience/mapper non-overlap evidence. Overlap
   blocks acceptance and requires a separately scoped contract/verifier decision.
2. Exposure: inventory all auxiliary/management/admin/HTTP listeners; explicit
   loopback, no wildcard/management forwarding and no assumption loopback alone
   protects an admin console. Shared-listener admin restrictions need actual
   reviewed routing; direct TLS may need a revised ingress design first.
3. Resources: propose20global/2subject sessions,20global/2browser transactions,
   rate limits,32KiB/8KiB records,64MiB Redis no-eviction and separate RSS budget.
   Atomic admission/OOM/failed logout must deny forwarding without false success.
   These are proposed controls, not configured/verified implementation behavior.

Evidence: existing venv pytest test_auth.py + test_auth_boundary.py29PASS2.01s,
exit0; diffcheck0; previewHTTP200/curl0. Register checked before and after edits.
No actual provider/token-purpose, saturation, admin-route or browser acceptance.
Build/static compile/UI/UX N/A for docs-only patch; unit regression PASS; DB/API
integration NOT_RUN; headless browser NOT_RUN; Windows LIVE_BROWSER_PENDING.
QA/security review is same-session self-review; independent gate remains BLOCKED.

Parent register14provisional:11WAITING,2BLOCKED,1IMPLEMENTED,0DONE; before/add/after
DONE0/0/0,14remaining; no exhaustive percentage. Three proposal corrections are
not accepted project tasks. Owner approval and separate review/setup still needed.
Updated existing contract, P01 evidence, tracker and resume; raw logs remain /tmp,
no credentials/source/assets added. Priorcb9c658CI52171976816SUCCESS; scoped
commit/push/CI checked after verification. No main merge or TEAM_READY claim.

URL http://127.0.0.1:8765/preview remains synthetic, HTTP200 only this batch.
Candidate IdP/BFF endpoints are not running. Next five: profile decision;
independent review; reviewed resource/ingress/setup rollback approval; actual
isolated provider claim/route tests; bounded BFF implementation/acceptance.
Stop on these approval gates only after rechecking Git/CI/register; continue
immediately if a prerequisite really becomes ready. No background execution.