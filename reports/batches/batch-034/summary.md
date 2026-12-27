# Batch 034 — Thai font investigation (PARTIAL)

The batch 33 Linux headless screenshot showed Thai tofu. The VM had no
`fc-list` executable, and `/usr/share/fonts/truetype` contained only the DejaVu
directory. As a diagnostic, downloaded the Ubuntu `fonts-tlwg-garuda-ttf` package
and extracted it into `/tmp/no7-thai-font-NsGC2scE`, without system installation.
An isolated fontconfig file included that directory and existing system fonts.

With the same built dashboard, blocked service workers and network requests
other than fulfilled build assets, Chromium rendered the Thai offline message.
The command returned success and produced `/tmp/no7-batch034-thai.png`; visual
inspection showed readable Thai where batch 33 showed boxes. This supports an
environment-font explanation for this VM, not a guarantee for every client or
screen. No application code was changed; this does not bundle a font or fix
Windows. Screenshot and font files are ephemeral and not release evidence.

No PostgreSQL binaries were found on PATH or at the checked conventional initdb
location; no listener was present on ports 5432, 8000, or 5173 at inspection.
That does not establish isolation or prove other services do not exist. No
database, API, Windows browser, integration, QA or security test was run in
this batch. `LIVE_BROWSER_PENDING`; five-task batch not completed.