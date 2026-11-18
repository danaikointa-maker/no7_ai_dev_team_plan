# Trading integration demo and hardening checklist

**Status: preparation checklist only; no demo or forward test has been run.** This
document authorizes no VM100 change, MT5 login, order, service enablement, or live
request. Risk thresholds and demo ownership remain explicit operator decisions.

## Entry gates

Do not schedule demo evaluation until every prerequisite below has a recorded owner
and evidence reference:

- [ ] P0 inventory has a timestamped, redacted VM100/service/worktree report.
- [ ] P1 offline contracts pass current local/CI checks and the integration PR is
      reviewed. A GitHub job with no assigned runner is not a pass.
- [ ] P2 service identity is provisioned, least-privilege scopes are enforced by
      Trading Pro, certificate-bound client credentials are proven, and a single
      server-side workspace/broker mapping is reviewed.
- [ ] P3 approved sanitized API fixtures and authenticated read-only data flow pass
      freshness, provenance, stale/disconnect and workspace-isolation review.
- [ ] P4 durable task/event runtime and cancellation/recovery behavior are reviewed;
      development and Gold queues, identities, storage and resource budgets are
      isolated.
- [ ] P5 historical/replay methodology, data windows, labels, model/prompt versions,
      reviewer rubric and owner-approved acceptance thresholds are recorded.
- [ ] P6 worker sandbox, tool/path/network policy, secret isolation, cleanup and
      PR-only write boundary have independent security evidence.
- [ ] ADR-002, ADR-005 and ADR-006 decisions required for the proposed deployment are
      recorded by their owners.

## Demo isolation and authority

- Use an explicitly designated demo account/environment with a named owner and a
  documented account-identification check. Never infer demo status from a label in a
  dashboard or a broker response alone.
- Keep production credentials and workspaces outside the demo worker's secret scope.
  Do not copy account passwords, API tokens, certificate private keys, or raw account
  payloads into Git, task content, logs, screenshots, or chat.
- Trading Pro remains the only source of truth for broker/account state and the only
  execution authority. AI output remains advisory. No development agent or Gold
  officer can call order, close, mode, account-write, or risk-write operations.
- If a later separately approved demo enables orders, require Trading Pro's
  deterministic Risk Engine and its configured human-approval policy for every order
  path. LLM output must never bypass, weaken, or rewrite those gates.
- Do not enable auto-start, auto-deploy, unattended execution or a production route as
  a side effect of demo setup.

## Risk controls and monitoring

The Trading owner must set and document numeric limits before a demo. Do not copy
example values or guess thresholds into policy:

| Control | Owner decision/evidence |
| --- | --- |
| Maximum position size, gross/net exposure and concurrent positions | Pending owner decision |
| Maximum daily loss/drawdown and stop condition | Pending owner decision |
| Allowed symbols, sessions, spread/slippage and stale-data limits | Pending owner decision |
| Human approval rule and authorized approvers | Pending owner decision |
| Demo duration, observation schedule and stop authority | Pending owner decision |

Observe API availability, certificate expiry/renewal, token rejection, workspace
binding, data age, broker disconnects, queue depth/lease expiry, cancellation latency,
budget use, Risk Engine denials and order reconciliation (if separately authorized).
Logs and metrics use bounded IDs/reason codes; they do not capture credentials,
private keys, raw account payloads or unfiltered model output.

## Stop, rollback and incident handling

Before a demo, rehearse a human-operated stop procedure that can:

1. disable the integration/service identity and prevent new requests;
2. stop future research/development task claims and cancel eligible in-flight work;
3. revoke/rotate compromised credentials or certificates through the approved owner;
4. preserve required task/audit evidence without pruning it (ADR-006 remains binding);
5. return the dashboard to an explicit disconnected/no-events state; and
6. confirm Trading Pro and MT5 return to the owner-declared safe state.

Record who may invoke each action, the out-of-band contact path and the verification
signal. Do not invent an automated “kill switch” that depends on the same failed
service being stopped.

## Evidence and closeout

Record the environment/account classification, code commits, approved policy versions,
scope/workspace IDs, snapshot hashes, observation window, human approvals, safety
denials, incidents, deviations and final owner decision. Exclude secrets and raw account
data. A successful demo is not production approval; production needs its own risk,
security, deployment and owner review.

| Sign-off | Owner / evidence reference |
| --- | --- |
| Trading owner | Pending |
| VM/operations owner | Pending |
| Security/identity reviewer | Pending |
| Risk Engine owner | Pending |
| Demo authorization and expiry | Pending |

See [`TRADING_INTEGRATION_PHASE_TRACKER.md`](TRADING_INTEGRATION_PHASE_TRACKER.md)
for current phase status and [`TRADING_RESEARCH_EVALUATION_V1.md`](TRADING_RESEARCH_EVALUATION_V1.md)
for research-quality evidence requirements.
