# Cross-machine development coordination

Owner decision: GitHub `main` is the shared integration baseline. A Git commit
records repository contents, not deployment, test acceptance, or work still
uncommitted on another machine. This document does not create a lock, scheduler,
or guarantee against simultaneous edits.

## Start and reserve work

1. Confirm repository, branch and `git status --short --branch`; preserve any
   uncommitted and untracked changes. Fetch `origin` without pruning. Compare
   the local branch to `origin/main` and inspect the actual incoming commits.
   Never reset, clean, overwrite, or force-push to make them match.
2. Share the machine/owner, branch, base commit, task ID, intended file scope,
   start time and expected handoff through a mutually visible coordination
   channel agreed by the team. Check for existing claims before starting.
   The channel and current claims are **not yet verified**. Until an agreed
   shared claim mechanism is in use, coordinate one writer at a time; a local
   register entry or branch name alone is not an exclusive claim.
3. Follow `01-MASTER-PLAN.md` and read `17-RESUME-STATE.md`, the latest available
   batch report, and source/tests before changing anything. If present in the
   checked-out revision, `19-MASTER-TASK-REGISTER.json` is a preliminary status
   register, not an exhaustive inventory or authoritative scheduler. Reconcile
   branch-specific changes and unresolved decisions.
4. Work in a separately named task branch. Coordinate shared files and dependencies
   before editing. A branch or worktree does not isolate services, ports or data.

## Handoff and integration

1. Record task ID, owner, branch/base, changed paths, tests with environment and
   outcomes, remaining work, blockers, and links to sanitized evidence. Clearly
   label self-review, NOT_RUN, and work not pushed. Do not publish credentials,
   private data, runtime artifacts, or restricted template source/assets.
2. Fetch again and compare the latest `origin/main` before integration. Review
   the combined changes, resolve overlaps with the other owner, and run relevant
   authorized checks. A commit or push is not independent QA or release approval.
3. Integrate to `main` only after required review and checks for that scope. Use
   ordinary non-force Git operations. If `main` moved, push is rejected, a conflict
   arises, or ownership is unknown, stop and reconcile rather than overwrite.
4. Other machines must fetch the resulting commit and explicitly integrate it
   only after preserving their own work. A successful push does not update their
   working trees. Report each machine's actual branch, commit and dirty state;
   until then synchronization remains unverified.

## Current checkpoint

One machine reported a **not-yet-integrated local checkpoint** through batch 045.
It and its supporting source, register and reports may not be in this revision.
In that local checkpoint,
P08-T001 remains IMPLEMENTED with independent QA and checker contracts pending;
the Windows live demo remains LIVE_BROWSER_PENDING. The register's 14 coarse
entries are not a project-wide denominator. Check current Git history and the
latest available checkpoint for updates rather than treating this paragraph as live state.
The other machine's branch, unpushed work and active task claims remain unknown
until its operator reports them.