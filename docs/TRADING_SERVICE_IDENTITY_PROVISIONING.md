# Trading Pro service identity provisioning runbook

Status: **pre-provisioning checklist only**. This document does not provision infrastructure or enable the No7 Trading Pro client. The selected design is Keycloak + Vault PKI for the `default` target workspace, but no issuer, realm, PKI mount/role, certificate owner, or concrete workspace binding has been supplied.

## Important compatibility gate

Keycloak documents client-credentials tokens from a confidential client with service accounts. Its documented certificate-bound access-token compatibility flow specifically describes authorization-code and hybrid token requests. Do not assume that choosing Keycloak proves the required combination of client-credentials, mTLS client authentication, and an `x5t#S256` certificate-bound access token. Prove that exact combination on the deployed Keycloak version and configuration before implementing or enabling the integration. The Trading Pro resource server must separately verify the token and the presented client certificate on every request. See the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/26.7.0/server_admin/) and [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html).

## Operator preparation

Record these non-secret values from the intended deployment. Do not put client secrets, access tokens, private keys, or Vault tokens in this document, Git, issue comments, or chat.

Before provisioning, run the offline policy check from the repository root:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/trading_identity_preflight.py
```

On Windows PowerShell, use `$env:PYTHONPATH="apps/api"; .venv\Scripts\python.exe scripts\trading_identity_preflight.py`. A successful result means only that the checked-in policy is schema-valid and disabled; `runtime_readiness` remains `not_verified`. The command makes no network requests and prints no configured endpoint values or credentials.

| Value | Required evidence |
| --- | --- |
| Keycloak version and HTTPS origin | Deployed version and verified TLS endpoint |
| Realm, issuer, token endpoint | Values confirmed from that realm's OIDC discovery metadata |
| Service client ID | Dedicated machine client; no human account or shared client |
| Vault version, PKI mount and issuance role | Existing or approved mount/role and the role's permitted identity names |
| Certificate rotation owner | Named operational owner and tested renewal/reload procedure |
| Trading Pro audience and scopes | Resource-server accepted audience and least-privilege read scopes |
| Workspace binding | Exact tenant, project, trading workspace, and broker IDs; `default` alone is not an identity |

## Provisioning sequence

1. **Confirm the server-side contract first.** Trading Pro must implement a separate service-token verifier, route-to-scope enforcement, audience and issuer validation, certificate binding validation, and an explicit principal-to-workspace binding. Keep human login authorization separate. Caller-supplied tenant/workspace headers must not select the authorized workspace.
2. **Prepare Keycloak.** Create a dedicated confidential OIDC client with service accounts enabled and only the required roles/scopes. Disable unused grants and avoid realm-wide/admin roles. Configure the agreed audience and issuer claims. Use client certificate authentication only after confirming the deployed Keycloak version supports the chosen token endpoint flow.
3. **Prepare Vault PKI.** Use an approved PKI hierarchy and a narrowly scoped role for this service identity. Restrict names/SANs and key usage to the identity needed by the deployment. Set issuance TTL within the organization's policy and define how the service replaces and reloads a certificate before expiry. Vault PKI issues X.509 certificates and supports short-lived issuance; actual limits come from the configured mount and role. See [Vault PKI](https://developer.hashicorp.com/vault/docs/secrets/pki) and [Vault PKI setup](https://developer.hashicorp.com/vault/docs/secrets/pki/setup).
4. **Keep key material out of source control.** Generate or issue the private key through the approved secret-management path, restrict filesystem/process access, and do not copy it into example config, logs, artifacts, or the dashboard. Store only non-secret endpoint/identity metadata in the policy config.
5. **Bind one workspace explicitly.** Obtain the exact tenant/project/workspace/broker IDs from the Trading Pro operator. Confirm Trading Pro resolves this mapping from the authenticated service principal and rejects absent, inactive, duplicate, wildcard, or ambiguous bindings.
6. **Run the interoperability proof in a non-production environment.** Using the deployed versions, prove all of the following before opening a live client path:
   - `client_credentials` succeeds only with the dedicated client certificate and obtains a short-lived token.
   - The returned token has the expected `iss`, `aud`, least-privilege scopes, and certificate confirmation claim (`cnf.x5t#S256`) matching the certificate used on the request.
   - A token without its bound certificate, with a different certificate, wrong audience/issuer, expired certificate, or unauthorized scope is rejected by Trading Pro.
   - Only the approved read routes succeed; writes, orders, account changes, portfolio/risk routes, and unapproved GET routes are denied.
   - The authenticated principal always resolves to the single configured workspace, irrespective of caller-provided workspace headers or query parameters.
7. **Exercise renewal and incident response.** Demonstrate certificate renewal, atomic replacement/reload, expiry alerting, old-certificate rejection/revocation, and the documented owner/on-call procedure. Vault's rotation guidance distinguishes end-entity replacement from CA/intermediate rotation; follow the deployed hierarchy's runbook: [Vault rotation primitives](https://developer.hashicorp.com/vault/docs/secrets/pki/rotation-primitives).
8. **Enable only after review.** Attach sanitized request/response evidence and the exact deployed versions to both repository change reviews. Keep `enabled: false` and `live_requests_enabled: false` until the Trading Pro implementation, route/scope policy, workspace binding, and the proof above are independently reviewed and approved.

For offline response-shape and broker/symbol binding checks on a sanitized bundle, see [`examples/trading-api-v1/README.md`](../examples/trading-api-v1/README.md). That preflight is not a live integration test or proof of fixture origin/approval.

## Acceptance record (fill only with non-secret values)

| Check | Result / evidence reference |
| --- | --- |
| Keycloak and Vault versions recorded | Pending |
| OIDC issuer and token endpoint verified | Pending |
| Client-credentials + mTLS certificate-bound token proof | Pending |
| Trading Pro verifier and route/scope enforcement deployed | Pending |
| Exact default-workspace IDs confirmed and bound server-side | Pending |
| Negative tests (wrong cert/claims/scope/workspace) rejected | Pending |
| Renewal, expiry alert, revocation, and rotation owner verified | Pending |
| Sanitized fixtures and cross-repository review complete | Pending |

Until every row is evidenced, the service identity remains unprovisioned and the No7 adapter remains offline/disabled. This runbook does not authorize VM100 changes, production provisioning, or trading actions.

## References

- [Trading Pro service identity readiness](TRADING_PRO_AUTH_READINESS.md)
- [Keycloak Server Administration Guide](https://www.keycloak.org/docs/26.7.0/server_admin/)
- [Vault PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [Vault PKI setup](https://developer.hashicorp.com/vault/docs/secrets/pki/setup)
- [Vault PKI rotation primitives](https://developer.hashicorp.com/vault/docs/secrets/pki/rotation-primitives)
- [RFC 8705: OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html)
