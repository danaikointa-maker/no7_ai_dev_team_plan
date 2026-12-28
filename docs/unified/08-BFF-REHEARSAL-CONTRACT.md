# BFF security and isolated identity rehearsal contract

Status: **OWNER-APPROVED REVIEW BASELINE; not implemented or approved for setup/deployment.** Owner selected
server-side BFF and Keycloak for isolated design/rehearsal only. This contract
sets acceptance requirements, not claims about existing controls. No provider,
browser login, shared session or adapter has been verified.

## Scope and dependencies

Browser -> BFF session -> user-scoped No7 bearer API is the proposed trust path.
No7 remains authoritative for project membership and task commands. Existing
Kanbo authentication and data are not imported or modified. Lamplark animation
is not evidence of worker state. Implementation depends on review and decisions
below; it must not introduce service-account impersonation or accept identity,
roles or tenant membership asserted by the browser or untrusted proxy headers.

## Contract for implementation and acceptance

| Boundary | Required behavior / evidence |
| --- | --- |
| Issuer and tokens | Pin the approved issuer and signing-key source; validate signature, issuer, lifetime and No7 audience. Forward only the authenticated user's access token to No7, never an ID token. Test exact actual provider claims against current No7 behavior, including multi-audience `azp`; do not relax verification to make a rehearsal pass. |
| Login and callback | Use authorization code with PKCE; bind one-time state and nonce to the initiating browser session and validate the ID token. Match an explicitly registered callback exactly; reject missing, mismatched, expired and replayed state, nonce or code. No open redirect; post-login destinations use an allowlist. |
| Account | Bind a provisioned active No7 account using an approved issuer/subject namespace. No email matching or automatic role grant. Current No7 subject-only lookup must not be mistaken for multi-issuer isolation. Unknown, disabled or unmapped users fail closed. Provisioning, collision handling and deprovisioning need owner decisions. |
| Session | Use an opaque unpredictable server-side session identifier; rotate at authentication and privilege changes. Use HTTPS-only, Secure, HttpOnly and an explicitly chosen SameSite cookie policy; minimize host/path scope. Tokens and secrets stay server-side, are redacted from logs, and require protected storage. Choose store, retention, idle and absolute lifetimes before implementation. |
| Mutations | Require CSRF protection bound to the session and strict origin validation on unsafe requests; reject missing/invalid protections. SameSite alone is not the sole defense. Never use GET for mutation. Trusted proxy and forwarded-header handling require explicit ingress configuration. |
| Authorization | Forward user-scoped requests and require No7 authorization per project and operation. Reject cross-project access and forged identity/project headers; BFF routing, UI visibility or matching emails never grants authority. Preserve No7 audit and transactional behavior. |
| Expiry and logout | Expired or revoked sessions cannot be reused. Define refresh concurrency and failure behavior, idle/absolute expiry, logout, provider revocation and an explicit maximum delay for detecting provider-side revocation. If timely detection cannot be guaranteed, document the residual window; local logout must invalidate the local session independently. |
| Failures and caching | Fail closed on identity, session-store or authorization failure. Do not expose tokens, codes or private errors. Return distinguishable unauthenticated, forbidden and unavailable outcomes without disclosing project existence beyond No7's policy. Prevent caching of private responses; no stale authorization or offline mutation fallback. |

## Isolated rehearsal design — not yet authorized or run

1. Owner selects an isolated host/environment and approves provider version,
   realm, synthetic issuer, confidential BFF client, No7 audience, exact callback,
   session store, trusted ingress and lifetimes. Record these without credentials.
   Avoid existing Kanbo, production services, databases, users and networks.
2. Review installation/start commands, dependencies, network exposure, cleanup,
   rollback and retention separately; obtain explicit approval before executing.
   Create only synthetic accounts and projects in explicitly isolated resources.
3. Capture sanitized claim shapes, not tokens, and verify issuer, audience and
   `azp` against No7. A single API audience with BFF `azp` passed synthetic tests;
   a multi-audience token with BFF `azp` was rejected. Actual Keycloak issuance is
   unknown; never alter policy or choose a client arrangement solely to force pass.
4. Test valid login and callback replay/mismatch, expiry, logout and refresh
   failures; CSRF and origin rejection; proxy-header forgery; disabled/unmapped
   account; same- and cross-project operations; audit behavior; provider/store
   outages; private caching; and session revocation within the approved bound.
5. Record versions, isolated target, commands, outcomes, skips, sanitized evidence
   and cleanup. Seek independent security/QA review and PostgreSQL concurrency
   verification before acceptance. Rehearsal success is not deployment approval.

## Adapter gates and decisions

Kanbo must use No7's scoped task API as the only intended task authority, preserve
version-conflict/error handling and disable writes when session or authorization
is unavailable. Inventory all legacy writers before cutover; do not migrate data
or silently dual-write. Lamplark must separately label demo/simulation, unknown,
stale and unavailable states; no animation or local state may imply real worker
telemetry. Its controls remain disabled until a separately accepted worker contract
exists. Both adapters require browser/build and cross-project authorization tests.

Owner decisions: environment/version; realm/issuer/client/audience; callback and
ingress; account provisioning and issuer namespace; session storage and lifetimes;
revocation detection bound; and isolated data lifecycle. Independent review and
target-specific deployment/rollback approval remain separate gates.

## Recommended isolated-development profile — approved for independent review only

Prepared 2026-12-27 at the owner's request to propose values, not to implement
them. All values below are **PROPOSED**. They are not environment configuration,
reserved ports, issued credentials or permission to install/start anything.
P01/P02 acceptance and independent review remain open.

### Owner decision — 2026-12-28

The owner explicitly approved the profile at commit `071b698` as the baseline
for independent review only. This resolves the owner review-baseline decision,
not technical acceptance of its assumptions or authorization to implement it.
The proposed values below remain subject to review findings and revision.
No installation, service startup, credential provisioning, trust/network change,
database operation, worker execution or implementation is authorized by this
decision. Independent QA/security review is still pending; the current session's
self-review does not satisfy it. P00 dependencies and P01/P02 acceptance remain
open. Review the pinned `071b698` profile and its source references; return findings
with file/line evidence, severity, residual risks and reviewer identity/scope.

### 1. Environment, endpoints and version

| Decision | Recommended value | Rationale / prerequisite |
| --- | --- | --- |
| Target | One native VM100 rehearsal under a dedicated unprivileged OS identity, separate private data directories and explicit process ownership | No Docker, no existing Kanbo/production databases or Redis; operator must accept resources and lifecycle first. |
| Provider | Keycloak **26.8.4** native distribution, OpenJDK **21 LTS**, exact JDK patch and archive digest recorded at setup approval | Official download/release pages identify 26.8.4 on the review date; supported-configurations lists JDK21. JDK25 is also supported and currently recommended by upstream; JDK21 is a supported baseline proposal, not a claim it is newest or installed. Review that trade-off and security updates before installation; do not download or install now. |
| Browser/BFF origin | `https://no7.test:8443` | Dedicated test hostname with host-only cookie, distinct from IdP; not the existing HTTP synthetic preview. |
| Provider origin | `https://idp.no7.test:8444` | Fixed hostname/issuer, direct TLS, no dynamic forwarded-host inference. |
| Realm / issuer | `no7-isolated` / `https://idp.no7.test:8444/realms/no7-isolated` | One issuer per disposable No7 database. Never change issuer against provisioned subject-only records. |
| Discovery / JWKS | Issuer plus `/.well-known/openid-configuration` / `/protocol/openid-connect/certs` | Verify discovery issuer and pinned HTTPS endpoints; never accept browser-supplied discovery URLs. |
| Callback | `https://no7.test:8443/auth/callback` exactly | GET query response, no wildcard callback or fragment; reject unregistered destinations. |
| Post-logout destination | `https://no7.test:8443/signed-out` exactly | Local logout is CSRF-protected POST; registered provider return destination does not perform local mutation. |
| Private backend | Candidate API `127.0.0.1:8100`; dedicated PostgreSQL 16.x cluster `127.0.0.1:55432`; dedicated Redis 7.x `127.0.0.1:56379` | Match existing CI major versions; exact maintained patches need setup review. Candidates only: inventory ports/ownership before approval; distinct DBs and least-privilege roles for Keycloak and No7. Do not reuse an existing cluster or listener. |

Both HTTPS listeners must bind only loopback. Browser workstation and VM must
resolve the two test hostnames to their own loopback addresses; approved private
SSH forwarding preserves the same ports and canonical names. Certificates need
matching SANs and explicit private-CA trust in browser, BFF and API. No TLS bypass,
public DNS/firewall/Cloudflare change, host-file edit or tunnel starts here. If
this routing/trust cannot be approved and tested, stop setup rather than replacing
HTTPS with localhost HTTP: current No7 auth requires HTTPS issuer and JWKS.
No reverse proxy is needed for this first profile; proxy headers are untrusted.
Any later TLS-termination proxy requires a separately reviewed ingress contract.

**All-interface inventory (review correction, proposed):** before startup list
every configured listener and its process owner, bind address, purpose and stop
procedure. This includes provider management/health/metrics and administration,
BFF diagnostics, API docs/metrics, database, Redis and any auxiliary HTTP listener.
Disable unused interfaces; required ones bind explicitly to IPv4 loopback, with
IPv6 disabled or separately verified loopback-only. A wildcard bind is a failed
gate even when a firewall currently hides it. No management/DB/Redis forwarding
is included in the browser-forwarding scope. The IdP admin console may share its
HTTPS listener: loopback alone is not admin authorization. Exclude admin routes
from browser rehearsal access with a reviewed path policy or demonstrate an
equivalent restriction before forwarding that listener; approve any separate
operator-only administration route independently. If direct TLS cannot enforce
the required route boundary, revise ingress design before setup rather than
assuming there is already a proxy. Verify actual listeners and route access
before and after startup/teardown; unknown exposure blocks rehearsal.

### 2. Clients, claims and account lifecycle

- BFF client `no7-bff-isolated`: confidential OIDC client, standard authorization
  code flow with mandatory PKCE S256, state and nonce; disable implicit flow,
  direct/password grants, service accounts, token exchange and offline access.
  Request `openid profile email`; no dynamic registration or browser-held secret.
- API resource identifier/audience `no7-api`: no login flows or service-account
  grants. No7 settings would pin the issuer/JWKS above and audience `no7-api`.
  BFF validates ID tokens for its own client; No7 receives only the user's access
  token. Do not confuse these two audiences.
  Verify the selected version's redirect-domain policy permits the proposed
  `.test` hostnames; a rejected callback is a setup blocker, not permission to
  enable wildcard redirects or turn off policy checks.
- Recommend a dedicated least-privilege API audience scope, with target access
  token `aud` containing only `no7-api` and `azp=no7-bff-isolated`, RS256 and
  `iss/sub/iat/exp`. This is an intended resource boundary, not a claim that a
  default mapper emits it. Inspect effective scopes, including role/account
  audience mappers; do not remove required authorization claims merely to pass.
  Current No7 rejects multiple audiences unless `azp` equals `no7-api`.
  If legitimate provider claims need multiple audiences, record incompatibility
  and seek a reviewed contract decision; never rewrite `azp`, forge claims,
  conflate client IDs or weaken No7 verification to force interoperability.
- Token-purpose acceptance is a deployment invariant still to prove, not an
  existing explicit API check. Current `auth.py` validates issuer, signature,
  audience, lifetime and conditional `azp`, but does not directly distinguish ID
  versus access token purpose. Verify actual BFF ID tokens never contain the API
  audience and cannot authenticate API calls, including effective audience-mapper
  configurations. Do not rely on an unverified token header or arbitrary claim
  alone. If ID-token/API-token acceptance overlaps, block the profile and submit
  a separately scoped verifier/provider-contract change with regression evidence;
  this document neither changes verification nor claims an exploitable overlap.
- Operator provisions synthetic users by exact subject in the dedicated No7 DB
  using existing audited provisioning behavior; no email matching, JIT account
  creation, directory federation, social login or old Kanbo import. Use synthetic
  `.test` email addresses and verified-email claims for the fixture; no mail sent.
  Default global role `user`; any bootstrap administrator is separately approved.
  Explicit No7 tenant/project memberships, not IdP roles, grant project access.
- Fixtures: two tenants/projects, an allowed member, a foreign-project member,
  disabled and unmapped identities, and same-email/different-subject collision.
  Deprovision by disabling No7 account/removing memberships with audit, invalidating
  BFF sessions and terminating provider sessions. Never repoint this DB to another
  issuer; realm reset requires a fresh isolated No7 DB and fixture reprovisioning.

### 3. Session and revocation policy

| Parameter | Proposed value / behavior |
| --- | --- |
| Store | Dedicated Redis instance, ACL-scoped BFF identity and `no7:isolated:bff:` keys; not merely a logical DB on existing Redis. No persistence/backups; restart intentionally invalidates sessions. Redis is already a project dependency, but no BFF store exists yet. |
| Secret protection | Server-only opaque 32-byte random session IDs; store keyed digests as lookup keys, protected token records and separate operator-managed encryption/HMAC keys outside Git. Redis/keys unavailable means 503, never in-memory fallback. Select established client/crypto libraries separately before implementation. |
| Cookie | `__Host-no7-session`, Secure, HttpOnly, SameSite=Lax, Path=/, no Domain; browser lifetime at most 3600 seconds. Server expiry is authoritative; rotate on login/privilege changes and invalidate old IDs. |
| Idle / absolute | 900 / 3600 seconds in BFF; align provider/client idle/max to 900/3600 and test effective settings, including provider grace windows. Absolute BFF expiry never slides. |
| Login transaction | 300-second one-time state/nonce/PKCE record bound to initiating browser; bounded records and rate limit. Failed/replayed/expired callback cannot create a session. |
| Access token | 120-second maximum lifetime; BFF must not forward expired tokens. Existing API verifier permits 30 seconds leeway; do not change it in this proposal. |
| Refresh | One refresh per session at a time with atomic record generation/CAS and bounded lock; refresh only near expiry, recheck local session before storing or forwarding. Enable provider refresh-token revocation/rotation with zero reuse if supported and verified; no offline refresh. Ambiguous timeout invalidates local session rather than retrying a possibly consumed refresh token. |
| Provider calls | 4-second individual deadline, bounded 8-second total request budget, no automatic retry for code exchange/refresh or mutations; outage returns 503 without forwarding or stale authorization. |
| Provider revocation | Introspect the access token on every authenticated BFF request, without positive-result caching; inactive means local invalidation/401, outage means 503. Actual disabled-user/logout/refresh behavior must be tested for the selected version. |

**Proposed rehearsal resource limits (not configured):** at most 20 authenticated
sessions globally, 2 per subject, 20 outstanding login transactions globally and
2 per initiating browser. Admit no more than 5 login attempts per minute per
browser and per observed loopback peer, plus 20 per minute globally; never trust
forwarded IPs for these counters. Shared SSH peers may be throttled together,
which is acceptable for this bounded synthetic rehearsal. A rejected login must
not terminate an existing session or call the provider. Return 429 with a bounded
Retry-After for admission/rate limits; return 503 for store/capacity uncertainty.
Count login transactions until consumption/expiry, including anonymous CSRF
records; rate-counter keys also have bounded count and expiry. Proposed maximum
serialized session/transaction sizes are 32 KiB/8 KiB; bearer tokens remain within
the API's existing 8192-character input limit. Oversized records/tokens fail closed
without truncation or partial session creation.

Recommend dedicated Redis maxmemory 64 MiB with no eviction, and an operator-
approved process memory ceiling above that value to allow allocator/connection
overhead; maxmemory is not a process RSS guarantee. Atomic admission/update must
not leave partial sessions or reservations after any rejected write. OOM/write
failure returns503 without token forwarding; no session eviction or in-memory
fallback. Logout must still invalidate a session under capacity pressure; if
invalidation cannot be confirmed, deny BFF forwarding until store health and
session validity are re-established, never report successful local invalidation.
Measure memory and saturation behavior before accepting these proposed limits.

Revocation bounds are proposals to measure, not current guarantees. Local logout
atomically invalidates the local session before attempting standard provider
logout; provider outage cannot restore it. Subsequent requests with that cookie
are denied; requests already admitted may still finish and committed task writes
are not undone. Browser backchannel logout is not assumed to exist.

For provider revocation, target refusal on the next request when introspection
reports inactive. Until actual provider evidence proves a tighter bound, budget
**180 seconds maximum residual access-token admission** (120-second token plus
existing API 30-second leeway plus a 30-second measured issuer/API clock-offset
budget), provided revoked sessions cannot obtain refreshed
tokens. Measure both direct API and BFF paths; BFF itself does not use expiry
leeway. This bound excludes work already admitted and is not an immediate-stop
guarantee. If refresh after revocation succeeds, lifetime exceeds 120 seconds or
observed admission exceeds 180 seconds or clock offset exceeds its budget,
acceptance FAILS; do not label it bounded.
No7 account/membership state is checked per request independently of token roles.

All unsafe BFF routes require session-bound CSRF token and exact Origin match;
missing Origin is rejected for this browser-only profile. SameSite is additional
defense, not a CSRF substitute. Login initiation and logout are protected POSTs;
OIDC callback GET is the narrowly scoped state/nonce/PKCE-validated exception.
Before authentication, use a distinct short-lived browser transaction cookie and
CSRF binding for login initiation; never require an already authenticated session
to initiate login. A forged cross-site initiation must not create a login session.
Private responses use `Cache-Control: no-store`; no identity/session/code/token
in logs, browser storage, artifacts or URLs beyond the unavoidable short-lived
authorization callback parameters, which must be excluded from access logs.
Prefer provider logout using registered client/return parameters without placing
an ID token in the URL; review actual endpoint requirements before implementation.
Do not log redirect query strings. If a token hint is needed, review a safe
supported transport separately rather than silently violating this contract.

### 4. Acceptance matrix — all NOT_RUN / pending approval

| ID | Required evidence before acceptance |
| --- | --- |
| BFF-DEV-01 | Operator accepts host identity, resource budget, exact versions/digests, ports, private directories, certificate trust, isolation and rollback. Browser and API resolve the same HTTPS issuer; invalid certificates, Host and forwarded headers cannot change it. Inventory all management/admin/HTTP/metrics listeners; test browser-forwarded admin-route denial and operator-only access. No public/wildcard listener or existing-service collision. |
| BFF-DEV-02 | Actual discovery/claim-shape evidence matches pinned issuer, RS256, intended API audience and BFF client; wrong issuer/audience/algorithm, ID token as API bearer, missing/expired claims and incompatible multi-audience tokens are denied. Test effective ID-token audience mappers and token-purpose non-overlap; current verifier has no explicit token-purpose check. Overlap blocks setup acceptance pending separate remediation. Sanitized shapes only, never tokens. |
| BFF-DEV-03 | Successful real synthetic login and callback replay/state/nonce/PKCE/callback mismatch, fixation, expired transaction and unsafe redirect cases; tokens remain server-side. Old session ID cannot be reused after rotation. |
| BFF-DEV-04 | Approved/foreign/disabled/unmapped/collision fixtures, project switch and membership revocation fail closed with No7 audit/persistence evidence; no email mapping, auto-grant or legacy write fallback. |
| BFF-DEV-05 | CSRF/Origin failures, untrusted headers, missing cookie and backend/store/provider outage yield documented 401/403/503 outcomes without private disclosure/caching, stale forwarding or unintended writes. |
| BFF-DEV-06 | Fake-clock unit tests plus real provider expiry/idle/absolute/logout/revocation measurements; concurrent refresh/logout and timeout cannot resurrect a session. Verify zero refresh reuse and the 180-second residual admission ceiling on BFF and API, including existing leeway and measured clock offset. |
| BFF-DEV-07 | Redis restart, missing encryption key and partial callback failure invalidate rather than recover sessions unsafely; no secrets in logs/traces; Redis and token storage permissions reviewed separately. Concurrent admissions respect global/per-subject/per-browser caps; oversized records, rate-counter saturation, Redis OOM and failed logout invalidation cannot create partial sessions, evict valid sessions, forward tokens or falsely report logout success. Verify429/503 and bounded cleanup. |
| BFF-DEV-08 | Isolated PostgreSQL API integration, browser refresh/persistence and five viewport flows; separate Windows/live demo evidence where required. Independent QA/security reviews findings and residual revocation window. Headless or synthetic signed-token tests alone do not accept real IdP behavior. |
| BFF-DEV-09 | Operator demonstrates shutdown/cleanup using exact owned process identities and dedicated paths; verifies no leftover listeners/session records/credentials and no change to existing preview, Kanbo, production or unrelated files. |

### 5. Lifecycle, alternatives and handoff

Prefer disposable PostgreSQL-backed identity/No7 databases and a separate
nonpersistent Redis process over H2 or in-process sessions: additional setup cost
buys representative persistence and fail-closed restart tests. A memory-only
session store would be simpler but does not exercise shared atomic refresh/logout
or store outages. A public callback or HTTP shortcut would reduce local trust
setup but violates this profile's isolation/HTTPS requirements; not recommended.

Before setup, operator approves service ownership, a measured CPU/RAM/disk budget,
supported PostgreSQL/Redis patch versions, private artifact paths, TLS trust and
cleanup manifest. No resource capacity or dependency availability is asserted here.
Limit rehearsal to one provider, one BFF and one browser worker; do not start an
AI worker. Retain sanitized acceptance summaries in Git; private traces at most
24 hours in operator-approved restricted storage, then explicit scoped cleanup.
Token/session records expire at their absolute bound; revoke synthetic credentials
and delete only manifest-owned test data at teardown. No production migration,
restore, global trust change or blanket directory deletion is authorized.

Sequence: owner approves/revises this profile -> independent contract review ->
reviewed setup/rollback authorization -> isolated installation -> bounded BFF
implementation with established libraries -> acceptance matrix -> separate QA/
security and live-demo gates. A rejected/failed rehearsal leaves existing auth and
preview unchanged; no traffic cutover, auto-migration or dual-write is introduced.
P01/P02 remain WAITING until their actual dependencies and acceptance are met.

Source basis (official pages checked 2026-12-27; recheck versioned documentation
before setup; `latest` pages can change):

- `https://www.keycloak.org/downloads` and
  `https://www.keycloak.org/2026/12/keycloak-2684-released` — release candidate basis.
- `https://www.keycloak.org/server/supported-configurations` — JVM/database basis.
- `https://www.keycloak.org/server/hostname` and
  `https://www.keycloak.org/server/reverseproxy` — fixed hostname/proxy boundary.
- `https://www.keycloak.org/docs/latest/server_admin/index.html` — audience scopes,
  sessions and refresh settings; effective behavior needs actual version tests.
- `https://www.keycloak.org/securing-apps/oidc-layers` — discovery, introspection
  and standard logout; no immediate revocation guarantee inferred.
- Local evidence: `apps/api/no7_api/auth.py`, `settings.py`, `provisioning.py` and
  `apps/api/tests/test_auth.py`; existing code is not BFF implementation.