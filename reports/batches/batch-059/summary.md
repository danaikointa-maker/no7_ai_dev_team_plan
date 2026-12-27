# Batch 059 — isolated BFF/Keycloak profile proposal

2026-12-27. Phase1 design slice, five bounded design tasks; not implementation
acceptance. Owner explicitly chose recommendations in the existing contract,
without installation or automatic implementation approval. SOLO, self-review.

1. Candidate environment/version/HTTPS loopback endpoints and trust/routing gates.
2. BFF client/API audience and exact existing azp compatibility; subject-only
   provisioning, isolated issuer/database and synthetic fixtures.
3. Session store, idle/absolute/transaction lifetimes, refresh races, logout and
   proposed measured revocation ceiling; no immediate-revocation claim.
4. Isolation, lifecycle, retention, cleanup, rollback and alternatives.
5. Nine acceptance scenarios, source cross-check and current auth regression.

Outcome: recommended profile appended to existing08 contract, not a new identity
engine. Corrected early150s ceiling to180s to include30s clock-offset budget;
revoked refresh or excess lifetime/offset invalidates the proposed bound. Clarified
anonymous login CSRF cookie and logout token-hint leakage. Official Keycloak
pages checked: downloads/release26.8.4, supported-configurations (JDK21 supported,
JDK25 recommended), hostname/reverseproxy, server-admin and OIDC endpoints.
Exact patches/digests/resources need setup review; nothing downloaded or started.

Verification: existing venv pytest test_auth.py + test_auth_boundary.py:
29 PASS in1.74s, exit0; mocked-JWKS/synthetic API tests, not actual Keycloak.
Register checker exit0 before metadata update:14provisional,0DONE,noerrors,
no unblocked. Final register/diff verification recorded with commit handoff.
Build/UI/browser/API-DB-provider integration NOT_RUN/N/A for documentation scope;
live Windows remains LIVE_BROWSER_PENDING. No new dependency/test framework.
QA/security is same-session read-only self-review, not independent acceptance.
Source inspection corrected nonexistentconfig.py to actualsettings.py; no source
change. No production/DB/service/worker/network mutation.

Affected: existing08 contract, register P01 evidence, tracker, resume and this
required batch report. No secrets or raw artifacts staged. Parent total14,
DONE before/add/after0/0/0;14remaining, unknown exhaustive project denominator.
Functional development progress is not claimed for these five proposal slices.

Preview retained http://127.0.0.1:8765/preview; HTTP200 checked on resume only,
not a shared-login URL. No new IdP/BFF URL is active. Prior319931b CI52170561723
SUCCESS. Branch checkpoint/team-baseline-20261227; new commit/CI inspect after
push. No main merge, TEAM_READY or production acceptance.

Next five: owner profile decision; independent contract review; reviewed setup/
rollback authorization; isolated installation and real claim tests; bounded BFF
implementation plus acceptance matrix. Each depends on the preceding actual gate.
Stop at approval/review boundary, not batch count. Continue only upon a real
approved dependency or scoped finding; no background agent.