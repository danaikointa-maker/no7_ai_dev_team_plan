import asyncio

import pytest
from no7_api.models import Base
from no7_api.provisioning import provision_user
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
