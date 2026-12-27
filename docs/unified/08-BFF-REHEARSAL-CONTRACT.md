# BFF security and isolated identity rehearsal contract

Status: **PROPOSED; not implemented or approved for deployment.** Owner selected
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