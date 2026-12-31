# Batch 065 — Register acceptance and synthetic preview

2026-12-31 · M0 · PARTIAL. Fast-forwarded from `1ca1afe` to owner policy
baseline `040483a`. No implementation patch or new bug fix in this batch.

- **P08-T001 DONE (internal development):** inspected the v1 schema, checker,
  focused tests, and existing evidence paths. Structural evidence, graph, counts,
  and redacted diagnostics were checked; evidence quality and approvals are not
  auto-attested, and dependency hints do not authorize execution. Python focused
  command (`test_task_register_governance.py` + `test_preview.py`): 27 passed.
  Full `python -m pytest -q`: 634 passed, 7 skipped, exit 0 with external DB/Redis
  opt-ins unset. Scoped Ruff lint/format passed. Self-review only, not a merge review.
- **P08-T002 PARTIAL evidence; remains BLOCKED:** started the existing preview
  on `127.0.0.1:8765` in a fresh synthetic SQLite directory (mode 700; DB 600).
  `/preview`, dashboard `/` and `/api/v1/status` returned 200; task creation returned
  201, task read-back succeeded, and missing credentials returned 401. Used an
  existing dashboard build; no fresh local frontend build or Chromium/Windows
  smoke result for this batch. Use the existing Windows SSH target plus loopback
  forwarding; no real IdP, Kanbo storage, workers, or production data were used.
- **P00-T001 BLOCKED:** verification covers only this preview process, not
  ownership or isolation of other VM100 services. Do not infer broader live scope.
- **Delivery:** owner baseline CI `52959461864` succeeded. Do not count branch CI
  as merge acceptance. Register is preliminary: 1 DONE / 13 remaining.