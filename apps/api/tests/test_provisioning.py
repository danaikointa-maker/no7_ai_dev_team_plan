import asyncio

import pytest
from no7_api.models import (
    AuditLog,
    Base,
    Project,
    ProjectMembership,
    Tenant,
    TenantMembership,
    User,
)
from no7_api.provisioning import (
    list_users,
    provision_user,
    resolve_actor_user_id,
    set_user_active,
    set_user_global_role,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def test_operator_provisioning_is_unique_and_role_limited() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            with pytest.raises(ValueError, match="leading or trailing whitespace"):
                await provision_user(
                    session,
                    oidc_subject="  trusted-subject  ",
                    email="owner@example.test",
                    display_name="Padded subject",
                )

            user = await provision_user(
                session,
                oidc_subject="trusted-subject",
                email="  OWNER@EXAMPLE.TEST  ",
                display_name="Approved operator",
            )
            assert user.oidc_subject == "trusted-subject"
            assert user.email == "owner@example.test"
            assert user.global_role == "user"

            with pytest.raises(ValueError, match="already exists"):
                await provision_user(
                    session,
                    oidc_subject="trusted-subject",
                    email="second@example.test",
                    display_name="Duplicate subject",
                )
            with pytest.raises(ValueError, match="global role"):
                await provision_user(
                    session,
                    oidc_subject="second-subject",
                    email="second@example.test",
                    display_name="Invalid role",
                    global_role="root",
                )
        await engine.dispose()

    asyncio.run(scenario())


def test_provisioning_rejects_malformed_emails_and_unsafe_display_names() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            for email in (
                "",
                "no-at-sign.example",
                "@example.test",
                "user@",
                "user@@example.test",
                "user@.example.test",
                "user@example.test.",
                "user@example..test",
                "user name@example.test",
            ):
                with pytest.raises(ValueError, match="email address is invalid"):
                    await provision_user(
                        session,
                        oidc_subject="subject-invalid-email",
                        email=email,
                        display_name="Invalid email",
                    )

            with pytest.raises(ValueError, match="at most 160 characters"):
                await provision_user(
                    session,
                    oidc_subject="subject-long-name",
                    email="long@example.test",
                    display_name="n" * 161,
                )

            with pytest.raises(ValueError, match="control characters"):
                await provision_user(
                    session,
                    oidc_subject="subject-control-name",
                    email="control@example.test",
                    display_name="Bad\tname",
                )

            assert (await session.scalars(select(User))).all() == []

            user = await provision_user(
                session,
                oidc_subject="subject-valid",
                email="valid@example.test",
                display_name="  Padded Name  ",
            )
            assert user.email == "valid@example.test"
            assert user.display_name == "Padded Name"

        await engine.dispose()

    asyncio.run(scenario())


def test_operator_deactivation_is_reversible_and_protects_the_last_super_admin() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            operator = await provision_user(
                session,
                oidc_subject="ops-subject",
                email="ops@example.test",
                display_name="Approved operator",
                global_role="super_admin",
            )
            member = await provision_user(
                session,
                oidc_subject="member-subject",
                email="member@example.test",
                display_name="Regular member",
            )

            with pytest.raises(ValueError, match="last active super administrator"):
                await set_user_active(session, oidc_subject="ops-subject", is_active=False)

            deactivated, changed = await set_user_active(
                session, oidc_subject="member-subject", is_active=False
            )
            assert changed is True
            assert deactivated.id == member.id
            assert deactivated.is_active is False
            unchanged, changed = await set_user_active(
                session, oidc_subject="member-subject", is_active=False
            )
            assert changed is False
            assert unchanged.is_active is False

            reactivated, changed = await set_user_active(
                session, oidc_subject="member-subject", is_active=True
            )
            assert changed is True
            assert reactivated.is_active is True

            with pytest.raises(ValueError, match="no user is provisioned"):
                await set_user_active(session, oidc_subject="ghost-subject", is_active=False)
            with pytest.raises(ValueError, match="OIDC subject is required"):
                await set_user_active(session, oidc_subject="   ", is_active=False)

            # Two active super admins means one may be deactivated.
            await provision_user(
                session,
                oidc_subject="ops-two",
                email="ops-two@example.test",
                display_name="Second operator",
                global_role="super_admin",
            )
            retired, changed = await set_user_active(
                session, oidc_subject="ops-subject", is_active=False
            )
            assert changed is True
            assert retired.is_active is False
            assert operator.email == "ops@example.test"

            stored = await session.scalar(select(User).where(User.email == "ops@example.test"))
            assert stored is not None
            assert stored.is_active is False

    asyncio.run(scenario())


def test_deactivation_refuses_to_orphan_tenants_and_projects() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            owner = await provision_user(
                session,
                oidc_subject="owner-subject",
                email="owner@example.test",
                display_name="Owner",
            )
            successor = await provision_user(
                session,
                oidc_subject="successor-subject",
                email="successor@example.test",
                display_name="Successor",
            )
            tenant = Tenant(name="Guarded tenant", created_by=owner.id)
            session.add(tenant)
            await session.flush()
            session.add(TenantMembership(tenant_id=tenant.id, user_id=owner.id, role="owner"))
            await session.flush()
            project = Project(tenant_id=tenant.id, name="Guarded project", created_by=owner.id)
            session.add(project)
            await session.flush()
            session.add(
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=owner.id,
                    role="owner",
                )
            )
            await session.commit()

            with pytest.raises(ValueError, match="last active owner") as raised:
                await set_user_active(session, oidc_subject="owner-subject", is_active=False)
            message = str(raised.value)
            assert "tenant 'Guarded tenant'" in message
            assert "project 'Guarded project'" in message
            assert "transfer ownership first" in message

            session.add(TenantMembership(tenant_id=tenant.id, user_id=successor.id, role="owner"))
            await session.flush()
            session.add(
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=successor.id,
                    role="owner",
                )
            )
            await session.commit()

            retired, changed = await set_user_active(
                session, oidc_subject="owner-subject", is_active=False
            )
            assert changed is True
            assert retired.is_active is False
        await engine.dispose()

    asyncio.run(scenario())


def test_deactivated_co_owner_does_not_count_as_a_successor() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            owner = await provision_user(
                session,
                oidc_subject="owner-one",
                email="owner-one@example.test",
                display_name="Owner one",
            )
            dormant = await provision_user(
                session,
                oidc_subject="owner-two",
                email="owner-two@example.test",
                display_name="Owner two",
            )
            dormant.is_active = False
            tenant = Tenant(name="Dormant successor", created_by=owner.id)
            session.add(tenant)
            await session.flush()
            session.add_all(
                [
                    TenantMembership(tenant_id=tenant.id, user_id=owner.id, role="owner"),
                    TenantMembership(tenant_id=tenant.id, user_id=dormant.id, role="owner"),
                ]
            )
            await session.commit()

            with pytest.raises(ValueError, match="last active owner"):
                await set_user_active(session, oidc_subject="owner-one", is_active=False)

            await set_user_active(session, oidc_subject="owner-two", is_active=True)
            retired, changed = await set_user_active(
                session, oidc_subject="owner-one", is_active=False
            )
            assert changed is True
            assert retired.is_active is False
        await engine.dispose()

    asyncio.run(scenario())


def test_operator_can_list_provisioned_accounts_in_a_stable_order() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            for subject, email in (
                ("subject-c", "c@example.test"),
                ("subject-a", "a@example.test"),
                ("subject-b", "b@example.test"),
            ):
                await provision_user(
                    session, oidc_subject=subject, email=email, display_name=email.split("@")[0]
                )
            await set_user_active(session, oidc_subject="subject-b", is_active=False)

            everyone = await list_users(session)
            assert [account.email for account in everyone] == [
                "a@example.test",
                "b@example.test",
                "c@example.test",
            ]
            assert [account.is_active for account in everyone] == [True, False, True]

            window = await list_users(session, limit=1, offset=1)
            assert [account.email for account in window] == ["b@example.test"]

            await set_user_global_role(session, oidc_subject="subject-a", global_role="super_admin")

            operators = await list_users(session, global_role="super_admin")
            assert [account.email for account in operators] == ["a@example.test"]

            retired = await list_users(session, is_active=False)
            assert [account.email for account in retired] == ["b@example.test"]

            active_operators = await list_users(session, global_role="super_admin", is_active=True)
            assert [account.email for account in active_operators] == ["a@example.test"]
            assert await list_users(session, global_role="super_admin", is_active=False) == []

            for kwargs in (
                {"limit": 0},
                {"limit": 201},
                {"offset": -1},
                {"global_role": "admin"},
            ):
                with pytest.raises(ValueError):
                    await list_users(session, **kwargs)
        await engine.dispose()

    asyncio.run(scenario())


def test_provisioning_cli_arg_parsing_guards_list_mode(monkeypatch) -> None:
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[3] / "scripts" / "provision_user.py"
    spec = importlib.util.spec_from_file_location("no7_provision_cli", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    monkeypatch.setattr(
        "sys.argv", ["provision_user.py", "--list", "--limit", "5", "--offset", "2"]
    )
    args = module.parse_args()
    assert args.list is True
    assert (args.limit, args.offset) == (5, 2)
    assert (args.role, args.inactive) == (None, False)

    monkeypatch.setattr(
        "sys.argv",
        ["provision_user.py", "--list", "--role", "super_admin", "--inactive"],
    )
    filtered = module.parse_args()
    assert filtered.list is True
    assert (filtered.role, filtered.inactive) == ("super_admin", True)

    monkeypatch.setattr("sys.argv", ["provision_user.py", "--subject", "s", "--promote"])
    promote_args = module.parse_args()
    assert promote_args.promote is True
    assert promote_args.email is None

    for invalid in (
        ["--list", "--subject", "s"],
        ["--list", "--limit", "0"],
        ["--list", "--offset", "-1"],
        ["--email", "a@example.test", "--display-name", "A"],
        ["--subject", "s"],
        ["--subject", "s", "--super-admin", "--promote"],
        ["--subject", "s", "--deactivate", "--demote"],
        ["--list", "--role", "admin"],
        ["--subject", "s", "--demote", "--role", "user"],
    ):
        monkeypatch.setattr("sys.argv", ["provision_user.py", *invalid])
        with pytest.raises(SystemExit):
            module.parse_args()


def test_account_changes_are_audited_with_optional_actor_attribution() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            operator = await provision_user(
                session,
                oidc_subject="operator-subject",
                email="operator@example.test",
                display_name="Operator",
                global_role="super_admin",
            )
            actor_id = await resolve_actor_user_id(session, "operator-subject")
            assert actor_id == operator.id

            target = await provision_user(
                session,
                oidc_subject="target-subject",
                email="target@example.test",
                display_name="Target",
                actor_user_id=actor_id,
            )
            _, changed = await set_user_active(
                session, oidc_subject="target-subject", is_active=False, actor_user_id=actor_id
            )
            assert changed is True
            _, unchanged = await set_user_active(
                session, oidc_subject="target-subject", is_active=False, actor_user_id=actor_id
            )
            assert unchanged is False

            rows = list(
                (
                    await session.scalars(
                        select(AuditLog).order_by(AuditLog.created_at, AuditLog.action)
                    )
                ).all()
            )
            assert [row.action for row in rows] == [
                "account.provisioned",
                "account.provisioned",
                "account.deactivated",
            ]
            assert {row.resource_type for row in rows} == {"account"}
            assert {row.tenant_id for row in rows} == {None}
            assert {row.project_id for row in rows} == {None}

            target_rows = [row for row in rows if row.resource_id == str(target.id)]
            assert len(target_rows) == 2
            assert {row.actor_user_id for row in target_rows} == {actor_id}
            assert target_rows[0].details["email"] == "target@example.test"
            # The operator's own creation row records no actor: nobody was signed in.
            operator_row = next(row for row in rows if row.resource_id == str(operator.id))
            assert operator_row.actor_user_id is None

            with pytest.raises(ValueError, match="not a provisioned account"):
                await resolve_actor_user_id(session, "unknown-subject")
            with pytest.raises(ValueError, match="actor subject is required"):
                await resolve_actor_user_id(session, "   ")
        await engine.dispose()

    asyncio.run(scenario())


def test_global_role_changes_are_guarded_audited_and_idempotent() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            operator = await provision_user(
                session,
                oidc_subject="root-subject",
                email="root@example.test",
                display_name="Root",
                global_role="super_admin",
            )
            target = await provision_user(
                session,
                oidc_subject="staff-subject",
                email="staff@example.test",
                display_name="Staff",
            )

            user, changed = await set_user_global_role(
                session,
                oidc_subject="staff-subject",
                global_role="super_admin",
                actor_user_id=operator.id,
            )
            assert changed is True
            assert user.global_role == "super_admin"

            repeat, changed_again = await set_user_global_role(
                session,
                oidc_subject="staff-subject",
                global_role="super_admin",
                actor_user_id=operator.id,
            )
            assert changed_again is False
            assert repeat.global_role == "super_admin"

            row = await session.scalar(
                select(AuditLog).where(
                    AuditLog.action == "account.global_role_changed",
                    AuditLog.resource_id == str(target.id),
                )
            )
            assert row is not None
            assert row.actor_user_id == operator.id
            assert row.details["previous_global_role"] == "user"
            assert row.details["global_role"] == "super_admin"

            # Two active super admins exist, so demoting one is allowed.
            demoted, changed_twice = await set_user_global_role(
                session,
                oidc_subject="staff-subject",
                global_role="user",
                actor_user_id=operator.id,
            )
            assert changed_twice is True
            assert demoted.global_role == "user"

            # The operator is now the only active super admin and must not be demotable.
            with pytest.raises(ValueError, match="last active super administrator"):
                await set_user_global_role(session, oidc_subject="root-subject", global_role="user")

            with pytest.raises(ValueError, match="global role is invalid"):
                await set_user_global_role(
                    session, oidc_subject="root-subject", global_role="owner"
                )
            with pytest.raises(ValueError, match="no user is provisioned"):
                await set_user_global_role(
                    session, oidc_subject="missing-subject", global_role="user"
                )
            with pytest.raises(ValueError, match="OIDC subject is required"):
                await set_user_global_role(session, oidc_subject="  ", global_role="user")
        await engine.dispose()

    asyncio.run(scenario())
