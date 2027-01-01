# Batch 080 — Dashboard motion preference and accessibility

2027-01-01 · M0 PARTIAL · baseline `632c6ac`.

- Resumed from Batch 079; paused all Domain, Cloudflare, VPN and network work.
  Register checker: 14 provisional tasks, 1 DONE, 11 WAITING, 2 BLOCKED,
  0 READY, 0 errors. The next Kanbo adapter remains behind shared identity and
  source/runtime acceptance gates; no gate was bypassed.
- Completed one bounded local Dashboard task from already-present uncommitted
  Motion UI work. Added Full/Balanced/Reduced/Off preference behavior, persisted
  only the non-secret preference in local storage, and kept the OS reduced-motion
  preference as an effective safety cap. Status copy distinguishes system
  reduced motion from a user-saved Off preference.
- Added regression coverage for valid/invalid modes, effective mode, duration,
  and status wording. TDD RED reproduced the missing `motionStatus` export;
  implementation then passed the focused and complete Dashboard unit suite.
- Verification: dashboard Node tests **69 passed**; TypeScript build **PASS**;
  Vite production build **PASS** to `/tmp/no7-motion-final-build`; Python preview
  and runtime-config tests **16 passed**; changed browser-smoke syntax and
  `git diff --check` **PASS**. An isolated Chromium reduced-motion check passed
  at 390×844 against a local-only artifact. Earlier isolated build also passed
  the five viewport matrix, before the final smoke-only assertion refinement.
- The canonical browser smoke against gateway 8082 is **NOT_RUN/PENDING** for
  this new artifact: the gateway currently serves an older fingerprinted build.
  No artifact was installed into `apps/dashboard/dist`, no service was restarted,
  and no Cloudflare, VPN, network, database or production configuration changed.
  Thus the owner-facing gateway does not yet expose this Motion UI change.
- During Batch 080 the dirty `tools/preview/server.py` and its two untracked
  backup files were preserved without inspection, edit, staging or commit.
  During the later Batch 081 pre-commit boundary check, `server.py` was inspected
  and found to log an unverified JWT issuer claim for diagnostics. That later
  finding was not modified in Batch 080; it remained unstaged and outside the
  authorized commit scope. No exact-SHA CI existed yet at the end of Batch 080.
- Register remains unchanged (1 DONE / 13 remaining); this local feature is not
  promoted to a parent acceptance state. Continue with isolated Kanbo adapter
  work only where it does not require shared identity, old data, worker or deploy.