# Bounded automatic bugfix

- Record failure and, for browser issues where safely available, screenshot/trace;
  investigate root cause, add a regression, fix minimally, rerun the failing test,
  relevant regression and browser checks. Do not expose secrets in evidence.
- At most three fix cycles per problem; repeated identical command failures follow
  the stricter existing two-retry stop rule. Mark unresolved BLOCKED and continue
  independent work. Never delete tests, suppress errors or present mock results as
  proof of a live system. Never automatically accept visual baseline changes.