# Trading Pro service identity readiness

> Assessment date: 2026-11-18. Read-only review of the separate local `Ai-Trading-Pro` checkout at `0e30a5724659e54a6b8a8aecae1451ed79c22585`. No files in that checkout were changed by this review.

## Current API authentication observed

The current API authenticates **human Trading Pro accounts**, not machine clients:

- `services/api_gateway/auth.py` creates HS256 JWTs signed with the Trading Pro `jwt_secret`; `sub` is a human email, `iss` is `no7-ai-trading-pro`, and `workspace` must match the configured runtime workspace. The default lifetime is 720 minutes.
- `services/api_gateway/deps.py:current_user` accepts an `Authorization: Bearer` token and also falls back to a `token` query parameter. It resolves `sub` against the local `users` table and derives permissions from the active user row and role.
- Trading endpoints use the human-user dependency. There is no OAuth client-credentials token endpoint, service principal, OAuth scope enforcement or mTLS certificate-bound token validation in the inspected source.
- For non-default tenants, the current dependency rejects most trading paths with `tenant runtime isolation is not configured`. It does not provide a service-client-to-trading-workspace mapping.

These observations mean the proposed mTLS policy is **not yet implementable against the current Trading Pro API**. The GET-only Dev Team client can attach a bearer token, but it cannot turn a human JWT into a machine identity or make the Trading Pro API enforce service-specific scopes. Do not supply a human password/JWT, place any token in a URL, or enable the live client to work around this gap.

## Additional read-route scope gap found in the Dev Team client

The initial Dev Team client had also exposed `/api/trading/live` and `/api/trading/performance`. Those endpoints use the current human-user dependency in Trading Pro, but they are **not** in the disabled first-scope policy (`market:read` and `analysis:read`). The live response includes account, risk state, limits and positions; performance returns equity history, metrics and trade aggregates. The current integration branch now removes both methods and routes them through the client's deny-by-default allowlist. They remain unavailable until separate scopes, server-side route mapping, and a review of which account/risk fields may cross the boundary are approved in both repositories. Do not treat “GET” alone as permission to expose account or risk data.

[`examples/trading-api-v1/README.md`](../examples/trading-api-v1/README.md) documents explicitly synthetic response-shape fixtures. They help exercise offline DTO assumptions but are not recorded from a deployment and do not establish runtime compatibility. Replace or supplement them with sanitized, operator-approved Trading Pro responses before live connectivity.

## Target contract before live requests

The disabled proposal in `config/trading/service-identity.example.json` is a target contract, not a claim that either runtime supports it. If the operator selects an authorization server that supports OAuth client credentials and RFC 8705, the first integration should use:

1. A dedicated machine principal per trading workspace, authenticated by mTLS and issued a certificate-bound token with audience `ai-trading-pro-read`, a maximum five-minute lifetime, and only `market:read` plus `analysis:read`.
2. A Trading Pro server-side allowlist binding that principal to exactly one tenant/project/trading workspace and the allowed scopes. Reject missing, inactive, wildcard and ambiguous bindings. Resolve the workspace from the authenticated principal, never from a caller-supplied tenant header.
3. A separate read-only auth dependency on Trading Pro. Keep human OIDC/JWT login and role checks separate; do not grant machine identity through a synthetic `users` row or the existing human `jwt_secret`.
4. An explicit GET-only route/scope map for health, symbols, candles, ticker and analysis. Portfolio/risk reads need separate scopes and review. Every order, close, mode, approval, account-write and risk-write route must refuse the machine principal.
5. No query-token authentication on the integration surface. The Dev Team client already sends credentials only in the Authorization header; Trading Pro should remove or reject query-token fallback for the service endpoints before launch.

If the selected provider cannot issue certificate-bound access tokens, stop and choose a reviewed alternative (for example a short-lived signed service JWT behind mutually authenticated TLS) with the same audience, workspace binding, scopes and replay protections. Do not silently fall back to the human HS256 login token.

## P2 acceptance evidence

P2 stays blocked until both repositories have separate reviewed changes and these checks pass:

- valid service identity can read only its one bound workspace and allowlisted read routes;
- wrong issuer, audience, expiry, missing scope, revoked principal and certificate mismatch are refused;
- missing/cross-tenant workspace bindings, caller-supplied tenant headers and query tokens are refused;
- every order, close, mode, risk-write and account-write path rejects the service identity;
- logs, error responses and task events contain no token, private-key material or certificate secret;
- contract tests use sanitized fixtures; no broker, MT5 or live order is used as an authentication test.

The implementation must stay disabled until the operator confirms the authorization-server product/issuer, token endpoint, certificate provisioning/rotation owner and the first approved trading workspace. Those values are intentionally absent from this repository.
