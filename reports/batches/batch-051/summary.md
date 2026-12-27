# Batch 051 — parent graph validation without double-counting

2026-12-27, P08-T001, SOLO. Five tasks: parent references/self/cycles regression;
DONE-parent guard; separate leaf totals; register/full regression; checkpoint/CI.
Three new regressions failed before source (3failed/9passed), then all12 focused
passed. Full618pass/7skip (625 collected), Ruff146 files PASS, README four test
count claims625. Existing legacy count fields preserved; leaf_* fields additive.
Current preliminary register remains14 leaves/0done/14remaining, no unblocked.

Does NOT implement verified evidence/approval service, full schema, scheduler or
claiming. Unknown requirements denominator stays unknown. Parent cancellation
requires existing nonblank approval; DONE children are necessary not sufficient
for parent acceptance. No auth/DB/service/UI changes. Browser/build N/A. Preview
retained. Self-review only; independent QA still pending.

CI5f0c1c7 success52163260837 recorded; docs checkpoint657d495 CI pending when
starting. New SHA pending after push. Continue to examine remaining checker
schema/type safety rather than manufacture ready integration tasks.