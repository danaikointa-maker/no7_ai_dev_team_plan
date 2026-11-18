# Development and Gold Trading lane separation

**Status: disabled policy contract only.** `config/trading-team.example.yaml` is not
loaded by the current runtime and defines no worker, queue, permission grant or broker
connection. The strict
[`trading-team-policy-v1.schema.json`](../config/trading-team-policy-v1.schema.json)
prevents the checked-in example from drifting into an enabled or execution-capable
configuration.

Run the offline policy preflight from the repository root:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/trading_team_policy_preflight.py
```

PowerShell:

```powershell
$env:PYTHONPATH = "apps/api"
python scripts/trading_team_policy_preflight.py
```

A successful result means the example matches the strict v1 schema. It does not prove
that any worker is sandboxed or that the runtime enforces these rules.

## Enforced example invariants

- Both `development` and `gold_research` lanes stay disabled.
- Development changes are scoped to isolated worktrees and PR-only writes; direct
  `main` pushes and production deployment are denied.
- Gold roles have only their listed read permissions. The lane cannot execute trades
  or override Trading Pro's Risk Engine; model output remains advisory.
- The integration is read-only, its only initial routes are the approved health,
  symbols, candles, ticker and analysis routes, and the identity has no workspace
  binding until a reviewed server-side mapping exists.
- Unknown policy fields, extra agents, changed role permissions, broad scopes and
  enabled flags fail validation.

Before implementing P6, the owner must approve the worker host, sandbox technology,
allowed tools/paths, outbound network policy, resource limits, cancellation/cleanup
behavior and audit boundary in ADR-005. A schema check does not replace sandbox escape,
credential isolation, cross-repository and PR-only-write acceptance evidence.
