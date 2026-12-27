"""Execute the additive Phase A migration only against a disposable database.

The deployed target remains PostgreSQL. SQLite is used here solely as a local
smoke database because this non-authoritative staging snapshot has no supplied
PostgreSQL service or complete Alembic environment. This test does not touch
any product database, source checkout, or deployment.
"""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from no7_api.models import Base
from sqlalchemy import MetaData, create_engine, inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

MIGRATION_PATH = (
    Path(__file__).resolve().parents[3]
    / "infra"
    / "migrations"
    / "versions"
    / "20261202_07_cross_project_projection.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location("cross_project_migration", MIGRATION_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cross_project_migration_upgrades_and_downgrades_disposable_sqlite(tmp_path) -> None:
    """The migration adds and removes only its five Phase A projection tables."""
    database_path = tmp_path / "phase-a-migration.sqlite"
    engine = create_engine(f"sqlite:///{database_path}")
    migration = _migration_module()

    # Make the migration's foreign-key parents available without pre-creating
    # any of the new Phase A tables that the migration must create itself.
    parents = MetaData()
    for table_name in ("users", "tenants", "projects"):
        Base.metadata.tables[table_name].to_metadata(parents)
    parents.create_all(engine)

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

    inspector = inspect(engine)
    expected = {
        "kanbo_project_links",
        "cross_project_events",
        "cross_project_run_cursors",
        "kanbo_project_projections",
        "kanbo_task_projections",
    }
    assert expected.issubset(set(inspector.get_table_names()))
    assert {column["name"] for column in inspector.get_columns("cross_project_events")} >= {
        "id",
        "link_id",
        "event_type",
        "payload",
        "signature_key_id",
    }
    assert any(
        index["name"] == "ix_cross_project_events_link_received"
        for index in inspector.get_indexes("cross_project_events")
    )

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()

    remaining = set(inspect(engine).get_table_names())
    assert expected.isdisjoint(remaining)
    assert {"users", "tenants", "projects"}.issubset(remaining)
    engine.dispose()


def test_cross_project_migration_compiles_for_postgresql() -> None:
    """Validate dialect-specific UUID/timestamptz DDL without touching a service."""
    output = io.StringIO()
    migration = _migration_module()
    context = MigrationContext.configure(
        url="postgresql://phase-a-disposable",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()

    ddl = output.getvalue()
    assert "CREATE TABLE kanbo_project_links" in ddl
    assert "CREATE TABLE cross_project_events" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "UUID" in ddl
    # COLUMN is reserved in PostgreSQL, including inside textual CHECK clauses.
    expected = "CHECK (\"column\" IN ('backlog','progress','review','done'))"
    assert expected in ddl
    model_ddl = str(
        CreateTable(Base.metadata.tables["kanbo_task_projections"]).compile(
            dialect=postgresql.dialect()
        )
    )
    assert expected in model_ddl
