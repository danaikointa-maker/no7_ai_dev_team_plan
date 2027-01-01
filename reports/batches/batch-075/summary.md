# Batch 075 — Lamplark phone visibility experiment

2027-01-01 · M0 PARTIAL · baseline `63eba02`, exact-SHA CI `53076676444` successful.

The phone overview at 390×844 places the camera approximately 238 scene units
from its target, beyond the original fog's far distance of 190. An isolated
copy with far distance 320 built successfully. In two intercepted-request
Chromium captures at 390×844, both with no page exceptions, the variant shows
the room and furniture more clearly. The baseline used Turbopack and the variant
used webpack, so this is diagnostic evidence, not a controlled regression pass.
Images are private on VM100 under `/tmp/no7-office-ab-shots-ETI4sO`.

Next: compare both versions using the same build options, check mobile and
desktop controls, then evaluate a viewport-aware fog setting that preserves
desktop lighting. `/office` remains unmounted. No original template, gateway,
Cloudflare, database or worker changes. Register unchanged.