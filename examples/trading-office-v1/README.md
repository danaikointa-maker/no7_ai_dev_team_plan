# Gold Virtual Office v1 event fixture

`events.synthetic.json` is a synthetic-only example of the
`trading.agent_task.state_changed` event shape. Its tenant, project, workspace, task,
run and source snapshot IDs are placeholders; the events were not emitted by a worker
and must never be treated as Trading Pro or agent activity.

The Gold Virtual Office preview imports these exact events for its explicit replay
button. It starts with an empty event list and renders every officer offline. The
fixture is not sent to an API, queue or database. The offline helper
`no7_api.contracts.validate_trading_office_fixture()` checks the wrapper, each event
against `config/trading/task-event-v1.schema.json`, workspace scope and event time.
Verify authorization again before any future persistence or display.
