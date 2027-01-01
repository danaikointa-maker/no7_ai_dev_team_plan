# Batch 076 — Controlled Lamplark phone comparison

2027-01-01 · M0 PARTIAL · baseline `3bdbc9f`.

- Built the isolated baseline with the same webpack options as the variant.
  The scene source differs only in the far fog distance (190 versus 320).
- Chromium software WebGL, 390×844: after the canvas resized and agent tags
  appeared, the variant visibly preserved room and furniture details that
  were obscured in the baseline. No page exceptions in either run. Private
  captures are in `/tmp/no7-office-controlled-3b2TAB` on VM100.
- Chromium clicked Walk in and Office in the variant without a page exception.
  This does not establish camera movement, meeting interactions, physical
  mobile GPU behavior, or Windows acceptance.
- The original template, gateway, Cloudflare, database and worker settings
  were not changed. `/dashboard` returned 200 and `/office` returned 404 on
  the loopback gateway. Register unchanged: 1 DONE / 13 remaining.

Next: test a viewport-specific adjustment while keeping the desktop scene
unchanged; verify camera and meeting interactions before mounting the demo.
Kanbo still needs a No7-backed adapter, not its own task engine on the gateway.