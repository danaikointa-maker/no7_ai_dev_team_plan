"""Disposable migration checks for U17 risky-action approval metadata."""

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
    / "20261202_10_unified_work_risky_action_approvals.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location(
        "unified_work_risky_action_approvals_migration",
        MIGRATION_PATH,
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_risky_action_approval_migration_upgrades_and_downgrades_disposable_sqlite(
    tmp_path,
) -> None:
    """The U17 migration adds only scoped, time-bounded decision metadata."""

    database_path = tmp_path / "unified-work-risky-action-approvals.sqlite"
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
    table_name = "unified_work_risky_action_approvals"
    assert table_name in inspector.get_table_names()
    columns = {column["name"] for column in inspector.get_columns(table_name)}
    assert {
        "id",
        "tenant_id",
        "project_id",
        "approval_request_key",
        "runtime_task_id",
        "requested_action",
        "request_sha256",
        "requested_by",
        "requested_at",
        "expires_at",
        "decision",
        "decided_by",
        "decided_at",
    } <= columns
    indexes = {index["name"] for index in inspector.get_indexes(table_name)}
    assert {
        "ix_uw_risky_approval_project_created",
        "ix_uw_risky_approval_project_task_created",
    } <= indexes

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()

    remaining = set(inspect(engine).get_table_names())
    assert table_name not in remaining
    assert {"users", "tenants", "projects", "unified_work_runtime_tasks"}.issubset(remaining)
    engine.dispose()


def test_risky_action_approval_migration_compiles_for_postgresql() -> None:
    """Validate its UUID/time-bound metadata DDL without a PostgreSQL service."""

    output = io.StringIO()
    migration = _migration_module()
    context = MigrationContext.configure(
        url="postgresql://unified-work-risky-action-approvals-disposable",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()

    ddl = output.getvalue()
    assert "CREATE TABLE unified_work_risky_action_approvals" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "UUID" in ddl
    assert "queue_admission" in ddl
    assert "shell_test_execution" in ddl
    assert "expires_at > requested_at" in ddl
