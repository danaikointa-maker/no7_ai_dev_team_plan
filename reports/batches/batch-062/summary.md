# Batch062 — browser verification and narrow-screen token form fix

2026-12-29; SOLO P08-T002 synthetic preview, one actual UI bugfix, not five
invented tasks. User requested browser execution, bug repair and rerun. No real
database, IdP, worker, listener, Tailscale Serve or SSH configuration changed.

## Findings and change

Preview PID85930 answers at127.0.0.1:8765; client18765 is a forwarded port, not
a server listener. This session cannot verify the user's workstation tunnel.
Synthetic credential was read from /preview in browser memory, never printed.
Node was absent from PATH, not uninstalled: reused existing private Node24.22.3,
Playwright browser and extracted shared libraries; installed nothing.

Initial browser flow passed, but screenshot inspection exposed a narrow/clipped
Bearer input. Added input-boundary regression before CSS change: failed at768px,
input width82.6875px. Existing two-column auto/minmax form consumed input space.
At <=900px use one-column registry form and zero child minimum width. Rebuilt
assets and reran browser: all five widths pass; inspected390px screenshot.
Regression now checks token field visibility/usable width, not just task panel.

## Evidence and limitations

- Node dashboard tests64passed, exit0; TypeScript/Vite build exit0.
- Focused preview/task API9passed, exit0; disposable test resources only.
- Chromium headless exit0: real synthetic create/detail/update; stale409; malformed
  list/detail; aborted list recovery;401 missing/bad token;404 missing project;
  forged Host403; refresh persistence/token cleared;51-row paging; saved feedback
  beyond page1; failed reload after write; lost POST response with one persisted
  row/no automatic retry; clear token/no localStorage or sessionStorage.
- Five viewports1920/1600/1366/768/390; no page exceptions. Expected injected
  network failures and403 operator-registry denial are not unexpected failures.
- Raw evidence /tmp/no7-web-mobile-{red,green}.txt,
  /tmp/no7-web-api-current.txt; screenshots /tmp/no7-m0-{width}.png remain local.
- Existing preview backend process was not restarted; current CSS dist was rebuilt.
  Browser result is not proof that the running backend loaded Batch061 code.
- QA is same-session self-review; Windows/noVNC LIVE_BROWSER_PENDING. Real IdP,
  PostgreSQL target acceptance and workstation/tailnet route NOT_VERIFIED.
- Full Python rerun633passed/7skipped in29.92s, exit0; first foreground run was
  interrupted by shell integration, so a captured bounded rerun was used.
  Evidence /tmp/no7-web-fulltests-final.txt. Exact-new-SHA CI remains to check.

No parent package DONE. Preserve existing synthetic fixture data; no blanket
cleanup. Next verify CI, establish actual client forwarded URL, and resume BFF
contract findings only under their own scope; setup approval remains separate.