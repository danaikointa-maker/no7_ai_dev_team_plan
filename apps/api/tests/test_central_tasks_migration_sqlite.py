"""Exercise only a disposable in-memory SQLite schema."""

import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from no7_api.models import Base
from sqlalchemy import MetaData, create_engine, inspect


def test_central_task_migration_up_and_down() -> None:
    path = (
        Path(__file__).resolve().parents[3]
        / "infra/migrations/versions"
        / "20261224_12_central_tasks.py"
    )
    spec = importlib.util.spec_from_file_location("central_task_migration", path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite:///:memory:")
    parents = MetaData()
    for name in ("users", "tenants", "projects"):
        Base.metadata.tables[name].to_metadata(parents)
    parents.create_all(engine)
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            inspector = inspect(connection)
            assert "central_tasks" in inspector.get_table_names()
            assert {column["name"] for column in inspector.get_columns("central_tasks")} == {
                column.name for column in Base.metadata.tables["central_tasks"].columns
            }
            assert {index["name"] for index in inspector.get_indexes("central_tasks")} == {
                "ix_central_tasks_project_created"
            }
            foreign_keys = inspector.get_foreign_keys("central_tasks")
            assert any(
                fk["constrained_columns"] == ["tenant_id", "project_id"]
                and fk["referred_table"] == "projects"
                for fk in foreign_keys
            )
            migration.downgrade()
            assert "central_tasks" not in inspect(connection).get_table_names()
    engine.dispose()
