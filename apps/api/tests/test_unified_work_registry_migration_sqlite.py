"""Disposable migration checks for the local unified-work metadata registry."""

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
    / "20261202_08_unified_work_registry.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location("unified_work_registry_migration", MIGRATION_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_unified_work_registry_migration_upgrades_and_downgrades_disposable_sqlite(
    tmp_path,
) -> None:
    """The additive migration creates and removes only its immutable metadata table."""
    database_path = tmp_path / "unified-work-registry.sqlite"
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
    assert "unified_work_records" in inspector.get_table_names()
    columns = {column["name"] for column in inspector.get_columns("unified_work_records")}
    assert {
        "id",
        "tenant_id",
        "project_id",
        "contract_type",
        "record_key",
        "document_sha256",
        "document",
        "recorded_by",
    } <= columns
    indexes = {index["name"] for index in inspector.get_indexes("unified_work_records")}
    assert {
        "ix_unified_work_records_project_created",
        "ix_unified_work_records_project_work_item",
    } <= indexes

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()

    remaining = set(inspect(engine).get_table_names())
    assert "unified_work_records" not in remaining
    assert {"users", "tenants", "projects"}.issubset(remaining)
    engine.dispose()


def test_unified_work_registry_migration_compiles_for_postgresql() -> None:
    """Validate UUID, JSON, and timestamp DDL without a database service."""
    output = io.StringIO()
    migration = _migration_module()
    context = MigrationContext.configure(
        url="postgresql://unified-work-registry-disposable",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()

    ddl = output.getvalue()
    assert "CREATE TABLE unified_work_records" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "UUID" in ddl
    assert "document JSON" in ddl
