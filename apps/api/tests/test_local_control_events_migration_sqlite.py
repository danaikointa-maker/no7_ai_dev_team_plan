"""Disposable migration checks for P4.1 local control-event persistence."""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from no7_api.models import Base
from sqlalchemy import MetaData, create_engine, inspect

MIGRATION_PATH = (
    Path(__file__).resolve().parents[3]
    / "infra"
    / "migrations"
    / "versions"
    / "20261202_11_local_control_events.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location("local_control_events_migration", MIGRATION_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_local_control_event_migration_upgrades_and_downgrades_disposable_sqlite(tmp_path) -> None:
    """The migration adds one append-only ledger plus one cursor and checkpoint table."""

    database_path = tmp_path / "local-control-events.sqlite"
    engine = create_engine(f"sqlite:///{database_path}")
    migration = _migration_module()

    parents = MetaData()
    for table_name in ("users", "tenants", "projects", "unified_work_runtime_tasks"):
        Base.metadata.tables[table_name].to_metadata(parents)
    parents.create_all(engine)

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

    inspector = inspect(engine)
    expected = {
        "local_control_events",
        "local_control_run_cursors",
        "local_control_run_snapshots",
    }
    assert expected.issubset(set(inspector.get_table_names()))
    event_columns = {column["name"] for column in inspector.get_columns("local_control_events")}
    assert {
        "id",
        "runtime_task_id",
        "run_id",
        "sequence",
        "event_type",
        "event_sha256",
        "payload",
        "received_at",
        "recorded_by",
    } <= event_columns
    cursor_columns = {
        column["name"] for column in inspector.get_columns("local_control_run_cursors")
    }
    assert {"last_sequence", "last_event_id", "event_count", "stream_state"} <= cursor_columns
    snapshot_columns = {
        column["name"] for column in inspector.get_columns("local_control_run_snapshots")
    }
    assert {
        "snapshot_sequence",
        "snapshot_event_id",
        "snapshot_sha256",
        "last_event_type",
    } <= snapshot_columns
    event_indexes = {index["name"] for index in inspector.get_indexes("local_control_events")}
    assert {
        "ix_local_control_events_project_run_sequence",
        "ix_local_control_events_project_task_received",
    } <= event_indexes

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()

    remaining = set(inspect(engine).get_table_names())
    assert expected.isdisjoint(remaining)
    assert {"users", "tenants", "projects", "unified_work_runtime_tasks"}.issubset(remaining)
    engine.dispose()


def test_local_control_event_migration_compiles_for_postgresql() -> None:
    """Validate PostgreSQL UUID/timestamptz and ordering invariants without a service."""

    output = io.StringIO()
    migration = _migration_module()
    context = MigrationContext.configure(
        url="postgresql://local-control-events-disposable",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()

    ddl = output.getvalue()
    assert "CREATE TABLE local_control_events" in ddl
    assert "CREATE TABLE local_control_run_cursors" in ddl
    assert "CREATE TABLE local_control_run_snapshots" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "UUID" in ddl
    assert "event_count = last_sequence + 1" in ddl
    assert "control.run.opened" in ddl
