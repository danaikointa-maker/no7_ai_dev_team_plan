# Integration matrix — acceptance and evidence

Snapshot 2026-12-24. Requirements are derived from the owner master prompt;
**NOT_RUN** is not a failure or pass. This is a preliminary matrix, not a complete
denominator for a readiness percentage. See [architecture](02-ARCHITECTURE.md).

| ID | Observable acceptance | Method / negative case | Current evidence / status |
| --- | --- | --- | --- |
| ID-01 | One authenticated user can switch all three views without a new login | browser flow; expired/revoked session refused | no shared session established; NOT_RUN |
| ID-02 | User without project access cannot read or mutate that project's data in any view | authenticated cross-tenant/project API and browser tests | No7 project RBAC source exists; unified target NOT_RUN |
| TASK-01 | Create/edit task in management UI, refresh, and see same canonical persisted state | isolated API + DB + browser test; failed transaction leaves no partial state | general shared task CRUD not established; NOT_RUN |
| TASK-02 | Board, timeline and office refer to same canonical task and project | compare IDs and state, switch project and test isolation | owner selected No7 for new system; UI integration NOT_RUN |
| TASK-03 | Concurrent conflicting task updates cannot silently overwrite | run concurrent requests with version contract | sequential stale-version SQLite test exists; concurrent PostgreSQL NOT_RUN |
| EVT-01 | Authorized views recover ordered changes after disconnect | disconnect/reconnect, duplicates, gaps, expired cursor and authorization change | HTTP control-event ledger exists; live transport NOT_RUN |
| AGT-01 | Office shows active work only with verified current worker evidence | missing/stale heartbeat, worker disconnect and UNKNOWN/OFFLINE cases | Lamplark simulation is not worker evidence; NOT_RUN |
| AGT-02 | Pause/resume/stop/retry are project-authorized, durable, bounded and auditable | denied actor, duplicate command, lease expiry and worker restart | worker/control command runtime not implemented; NOT_RUN |
| AI-01 | Advisory is denied for inaccessible project, disabled mode, invalid input or failed audit | isolated API tests; never log prompt/response | focused tests exist; real IdP/DB target NOT_RUN |
| AI-02 | Model data handling, retention, network boundary and global load limits meet policy | approved policy review plus isolated multi-process/load tests | policy and distributed controls unresolved; NOT_RUN |
| SEC-01 | No template source/assets published without redistribution rights | provenance/license review and explicit scoped staging | owner confirms project-use rights, not redistribution; local-only ignore; independent review pending |
| OPS-01 | Approved native staging can be backed up and restored without data loss | isolated restore drill and operator review | real target backup/restore NOT_RUN |
| QA-01 | Test, review and approval gate precedes a completed work claim | synthetic end-to-end execution with recorded artifacts | actual worker/E2E and independent QA NOT_RUN |

## Work order and exclusions

Identity and authoritative data contracts precede task UI integration; verified
worker state and event delivery precede live 3D mapping. No rollout, migration,
extra database, real-data access or target deployment follows from this matrix.
Owner has authorized project-use template modification/build, not redistribution;
actual target deployment requires separate approval. Keep evidence and blockers in
[14-PROGRESS-TRACKER.md](14-PROGRESS-TRACKER.md).

The owner selected a server-side session/BFF; the remaining decision gates are in
[07-IDENTITY-SESSION-DECISION.md](07-IDENTITY-SESSION-DECISION.md). It is not implemented.