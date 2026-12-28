# Bounded automatic bugfix

- Record failure and, for browser issues where safely available, screenshot/trace;
  investigate root cause, add a regression, fix minimally, rerun the failing test,
  relevant regression and browser checks. Do not expose secrets in evidence.
- At most three total attempts per root cause (initial attempt plus at most two
  retries), as defined by V5 execution defaults; obey any stricter environment
  limit. Do not reset the budget by renaming the same issue. Mark unresolved BLOCKED and continue
  independent work. Never delete tests, suppress errors or present mock results as
  proof of a live system. Never automatically accept visual baseline changes.