# Batch 071 — Protected Officer preview

2027-01-01 · M0 PARTIAL · verified on base `72c17f6` after fast-forward.

Batch 067 and 070 documented the original Host guard. Direct Officer Host
requests reproduced `403 Loopback preview only` on the 8082 origin.
Officer ingress still points to 8082; the observed rule has a loopback Host
override and no configured connector-side Access audience. Preserve the
original Officer Host for protected mode rather than rewriting it to loopback.

The optional user unit environment file is `/home/danai/.config/no7/preview-access.env`.
Set `NO7_PREVIEW_ACCESS_ISSUER` to the Access team HTTPS origin and
`NO7_PREVIEW_ACCESS_AUDIENCE` to the Officer application's AUD tag, both
obtained from the Cloudflare Zero Trust dashboard. No token, cookie, OTP or
signing private key belongs in this file. Keep Officer behind the existing
Access policy; remove the loopback HTTP Host override. Cloudflare Tunnel
`Protect with Access` can also validate the same assertion at the connector.
Restart only `no7-officer-preview.service` after setting both values. To roll
back protected mode, move the environment file aside and restart the unit.

The origin uses RS256 and configured issuer/audience, checks expiry and
requires the Access assertion on all Officer requests. It ignores forwarded
identity/address headers and remains bound to 127.0.0.1:8082. The synthetic API
bearer remains separate. Loopback works without changing its existing client.
Test JWKS and signed fixtures verify the application gate, not live Cloudflare
login. The real issuer/AUD are not provisioned; browser acceptance pending.
Kanbo, Lamplark, Agents, Chat and Settings are not mounted. Register unchanged:
1 DONE / 13 open (11 WAITING, 2 BLOCKED).

## Verification

- PASS: full Python suite, 637 passed / 7 skipped (644 collected); Ruff lint
  and formatting checks. Test JWKS covers a cold-cache outage; cached known
  keys can still verify tokens while the cache is valid.
- PASS: Dashboard 64/64 and TypeScript/Vite build. VM100 loopback `/preview`
  and built JS/CSS returned 200; the user unit is active/enabled, bound only
  to `127.0.0.1:8082`, and `/health/live` returned `alive`.
- PASS (anonymous HTTP only): public `/preview` and `/dashboard` returned 302
  without a session. Direct Officer Host without JWT returned 403 at the origin.
- BLOCKED: issuer and AUD have not been provisioned; the observed loopback
  Host override still needs removal. The remote ingress and Access policy were
  not changed in this batch. Authorized public rendering and live public API
  verification were NOT RUN. Chromium was unavailable on VM100; Windows and
  WebGL remain pending. QA/security assessment is same-session self-review.