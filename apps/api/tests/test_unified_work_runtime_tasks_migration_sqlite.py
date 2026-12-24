"""Disposable migration checks for non-executing Unified Work runtime-task controls."""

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
    / "20261202_09_unified_work_runtime_tasks.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location(
        "unified_work_runtime_tasks_migration", MIGRATION_PATH
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runtime_task_migration_upgrades_and_downgrades_disposable_sqlite(tmp_path) -> None:
    """The migration creates only the immutable non-queue control table."""

    database_path = tmp_path / "unified-work-runtime-tasks.sqlite"
    engine = create_engine(f"sqlite:///{database_path}")
    migration = _migration_module()

    parents = MetaData()
    for table_name in ("users", "tenants", "projects"):
        Base.metadata.tables[table_name].to_metadata(parents)
    parents.create_all(engine)

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

    inspector = inspect(engine)
    assert "unified_work_runtime_tasks" in inspector.get_table_names()
    columns = {column["name"] for column in inspector.get_columns("unified_work_runtime_tasks")}
    assert {
        "id",
        "tenant_id",
        "project_id",
        "runtime_task_id",
        "plan_id",
        "plan_sha256",
        "work_package_id",
        "queue_admission_state",
        "queue_state",
        "execution_state",
        "document",
        "registered_by",
    } <= columns
    indexes = {index["name"] for index in inspector.get_indexes("unified_work_runtime_tasks")}
    assert {
        "ix_unified_work_runtime_tasks_project_created",
        "ix_unified_work_runtime_tasks_project_work_item",
    } <= indexes

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()

    remaining = set(inspect(engine).get_table_names())
    assert "unified_work_runtime_tasks" not in remaining
    assert {"users", "tenants", "projects"}.issubset(remaining)
    engine.dispose()


def test_runtime_task_migration_compiles_for_postgresql() -> None:
    """Validate UUID, JSON, timestamp and fixed non-executing states without a service."""

    output = io.StringIO()
    migration = _migration_module()
    context = MigrationContext.configure(
        url="postgresql://unified-work-runtime-tasks-disposable",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()

    ddl = output.getvalue()
    assert "CREATE TABLE unified_work_runtime_tasks" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "UUID" in ddl
    assert "document JSON" in ddl
    assert "registered_not_enqueued" in ddl
    assert "not_admitted" in ddl
