# Shared identity and session — decision preparation

**OWNER SELECTED A: server-side session/BFF.** No session bridge, identity mapping,
gateway or login is implemented or authorized by this document. The new system
is separate from old Kanbo data; do not match users by email or import accounts.

## Observed source boundaries

- No7's `get_current_user` verifies an OIDC bearer token and looks up an active
  provisioned No7 user by subject. Project membership is checked separately.
- Kanbo has its own cookie-backed user session and workspace/project access.
  A gateway route or matching email does not establish a trusted shared user.
- Lamplark is a scripted office; its browser state is not identity or evidence
  of actual worker execution. Current gateway routing is not shared login.

## Candidate models

| Model | Mechanism | Trade-offs / unresolved |
| --- | --- | --- |
| A: server-side session/BFF | A trusted server owns a browser session and invokes No7 using the user's authorized token. Both UI paths use that session. | Tokens stay server-side, but requires a concrete BFF, secure cookie scope, CSRF/origin controls, expiry/revocation, storage, and deployment design. |
| B: browser OIDC client | Browser performs an appropriate authorization-code login and sends its token to No7. | Fewer server session components; token exposure, XSS, lifecycle, per-view refresh and multi-tab handling need explicit design and validation. |
| C: separate sessions | Keep each current identity boundary; no shared writes until a trustworthy server mapping exists. | Safest interim behavior but does not meet one-login requirement. |

The owner selected A. Implementation still requires threat review and evidence
that the chosen IdP supports the intended flow. Do not
assume a BFF, provider, token exchange, session store, or role mapping exists.

## Owner-selected isolated IdP candidate: Keycloak

The owner selected Keycloak for design and an isolated rehearsal, not installation
or deployment. Version, realm, client identifiers, callback origin, environment,
session storage, provider operations and approval remain undecided.

Keycloak documentation describes authorization-code exchange and audience mappers
for access tokens. Source references: `https://www.keycloak.org/securing-apps/oidc-layers`
and `https://www.keycloak.org/docs/latest/server_admin/` (audience section).
No7 currently verifies RS256, issuer, configured audience, required `exp`, `iat`,
and `sub`, and requires `azp` to equal its configured audience if `aud` is a list
containing more than one value. Keycloak token shape and this additional `azp`
rule must be tested together with synthetic tokens before choosing a configuration;
do not weaken verification or assume the BFF client and API audience coincide.
No7 provisions users by subject; cross-issuer subject namespace and lifecycle
must be settled, not inferred from email. No7 project roles remain authoritative.

Synthetic signed-token tests now document current behavior: a single `no7-api`
audience with `azp=no7-bff` is accepted; a multiple-audience token with that same
`azp` is rejected, while `azp=no7-api` passes. This is a local mocked-JWKS test,
not evidence of the claims issued by an actual Keycloak configuration. The
provider/BFF client and mapper configuration must be tested before deployment.

## Required contract before implementation

1. Choose the provider/environment, subject namespace and account provisioning;
   No7 server-side project membership is authoritative, not browser fields.
2. Define token audience, secure browser session lifetime, logout and revocation,
   server-side storage, session rotation, CSRF/origin and proxy trust boundaries.
3. Explicitly define tenant/project context and ensure each request is authorized;
   prevent accepting client-supplied identity headers or email-only mapping.
4. Specify outages, expiry, refresh, no caching of private API results, and safe
   behavior if No7 or identity services are unavailable. No fallback to Kanbo writes.
5. Validate synthetic login, expiry, logout, session fixation, CSRF, missing/invalid
   credentials, project switch, cross-tenant and revoked-member cases end to end.
   Confirm a safe isolated environment before browser tests; no target assumption.

Target identity, DB and ingress inspection, real data, dependency installation and
deployment require their existing separate approvals and rollback. Independent
security/QA review and applicable license obligations remain open.