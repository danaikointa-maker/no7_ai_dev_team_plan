# AI Trading Pro integration phase tracker

Updated: 2026-11-18. This tracker maps the integration gates in
[`PARALLEL_TRADING_INTEGRATION.md`](PARALLEL_TRADING_INTEGRATION.md) to verified
repository state. “Prepared” means offline work exists; it does not mean deployed,
accepted, or safe for live requests.

## Current state

| Phase | State | Evidence available | Work still required to close |
| --- | --- | --- | --- |
| P0 — VM100 and trading-process inventory | **Read-only inventory captured; Docker visibility and one local port remain unresolved** | Snapshot at 2026-11-18 06:02 UTC: `ai-server`, Linux 5.15; API health 200 in development/simulate mode on loopback; Redis loopback; clean Trading Pro `main` at `0e30a572`; resource headroom recorded; API process runs under user `tmux`; MT5 demo bridge is reported disconnected. `docker ps` is denied for `danai`; `127.0.0.1:36613` is unidentified. Full evidence and the temporary localhost tunnel command are in [`VM100_READ_ONLY_INVENTORY.md`](VM100_READ_ONLY_INVENTORY.md). | Have the VM owner identify the listener on 36613 and provide an approved way to inventory containers if needed. Use only the documented operator-started tunnel for local health checks; decide on the long-term authenticated access path before P2. Do not add `danai` to the Docker group, bind API/Redis to the LAN, restart, install, or change firewall/services as part of this phase without a reviewed plan. MT5/Demo acceptance remains separate. |
| P1 — Contracts and offline read-only client | **Prepared; current CI unverified** | Typed GET-only client, strict route/scope allowlist, advisory schemas, chart projection, office projection and synthetic fixtures are in this branch. Offline preflight commands pass locally. | Restore GitHub Actions runner availability and obtain green Python/dashboard CI for the current head. Then review/accept the integration PR; do not merge automatically. |
| P2 — Service identity and workspace authorization | **Blocked on provisioning and Trading Pro implementation** | Keycloak + Vault PKI selected; disabled policy and operator runbook exist. | Provision Keycloak realm/client and Vault PKI role; record non-secret issuer/realm/token endpoint/mount/role and rotation owner. Obtain exact tenant/project/workspace/broker IDs. Implement a separate service verifier, scopes, mTLS certificate binding and server-side identity-to-workspace mapping in Trading Pro under its own reviewed change. Prove client-credentials + certificate-bound token on the deployed versions. |
| P3 — Trading Desk and real data feed | **Offline preparation complete; deployment acceptance pending** | Synthetic chart and Gold office remain explicitly offline. `trading_api_fixture_preflight.py` validates sanitized bundle shape and broker/symbol binding without network access. | Obtain operator-approved sanitized responses from the intended Trading Pro deployment; review provenance and privacy; run the fixture preflight; replace or supplement synthetic fixtures without mixing the labels. Complete authenticated UI feed, stale/disconnect/reconnect behavior and route/data approval after P2. |
| P4 — Task orchestration | **Contract/proposal only** | Strict Gold task/event/snapshot contracts and offline transition validation exist. PostgreSQL task-store/lease plus Redis Streams reconciliation is documented as a proposal. | Owner resolves ADR-002 transport/commit boundary and ADR-006 retention. After P2/P3 gates, implement reviewed migrations, idempotent submissions, durable leases/fencing, cancellation, retries, outbox/replay, separate queues/quotas and recovery evidence. No model worker is enabled yet. |
| P5 — Research agents and Gold Virtual Office | **Synthetic presentation only; evaluation protocol drafted** | Officer roles, event projection and synthetic replay exist; the office defaults to no events. [`TRADING_RESEARCH_EVALUATION_V1.md`](TRADING_RESEARCH_EVALUATION_V1.md) defines staged evidence and quality review; it is not yet executed or approved. | After P4, implement advisory-only research workers, evidence/snapshot binding, bounded model/provider access, human review and replay/evaluation using approved market data. Show only persisted validated events in live office mode. |
| P6 — Development coding automation | **Disabled lane policy contract prepared; runtime not implemented** | The strict schema and [`DEV_TRADING_LANE_SEPARATION.md`](DEV_TRADING_LANE_SEPARATION.md) pin both lanes off, Dev PR-only isolation, and Gold advisory/no-execution roles. | After P4/P5 and ADR-005 approval, implement worker sandbox, allowed-path/tool policy, cancellation/resource budgets, independent CI and audit. Prove it cannot cross into Trading Pro credentials, queues, MT5 or execution permissions. |
| P7 — Demo evaluation and operational hardening | **Checklist prepared; no demo run** | [`TRADING_DEMO_HARDENING_CHECKLIST.md`](TRADING_DEMO_HARDENING_CHECKLIST.md) records entry gates, owner-set limits, isolation, stop/rollback and sign-off evidence. | After prior phases pass, execute separately approved demo/forward evaluation, reconcile VM100 and MT5 state, verify backup/restore, alerts, rollback and operator sign-off. Never use LLM output as a direct order path. |

## Five-phase work batches

The integration plan has eight numbered phases, P0–P7. To keep continuation work
reviewable, track delivery in five-phase batches while respecting dependencies:

1. **Batch A — P0–P4:** P0 inventory, P1 contracts, P2 identity, P3 market view and
   P4 orchestration. Current branch has substantial P1 groundwork and offline P3/P4
   preparation; P0 and runtime acceptance remain open, while P2 is a hard dependency
   for live P3/P4.
2. **Batch B — P5–P7 plus carry-over:** Gold research/office, isolated dev automation,
   demo/hardening, and any unfinished P0–P4 gates. This batch cannot be declared done
   until its dependencies have passed; offline mockups do not count as runtime
   acceptance.

## Immediate next actions

1. Repository owner restores GitHub Actions execution; latest checks failed with no
   runner assigned and no steps started. This is not a code-level test result.
2. Unlock/load the VM100 SSH key into the local agent, then complete the read-only
   inventory. Provision Keycloak/Vault only after the inventory and deployment plan;
   share only non-secret endpoints/IDs and never send tokens, passwords, or keys.
3. Trading Pro maintainer implements and reviews the service verifier and exact
   workspace mapping in the Trading Pro repository.
4. Operator supplies sanitized, approved response fixtures and the ADR owner records
   the ADR-002/ADR-006 decisions.
5. Resume P3 authenticated read-only UI, then P4 durable orchestration, followed by
   P5, P6 and P7 in dependency order.

## Safety status

The No7 adapter remains opt-in and disabled. No VM100 state, MT5 account, broker
connection, live request, order path, production credential or Trading Pro source was
changed by this tracker. Existing user modifications in the active Trading Desk and
parallel integration plan are not part of this tracker change.

## Latest access-path check — 2026-11-18

The operator-started SSH tunnel forwarded local `127.0.0.1:18080` to VM100's
`127.0.0.1:8000`. Through it, health returned `200 OK` with `development/simulate`,
and an unauthenticated `GET /api/market/symbols` returned `401`. No token was sent.
This proves the tunnel and current human-auth boundary only. It is not machine identity,
workspace-isolation evidence or a real market/MT5 feed acceptance.
