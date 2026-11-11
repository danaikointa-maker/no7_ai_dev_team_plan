import asyncio
from uuid import uuid4

import pytest
from no7_api import redaction
from no7_api.models import Base, Tenant, User
from no7_api.tenants import _audit as tenant_audit
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def test_sensitive_keys_are_dropped_at_any_depth() -> None:
    cleaned = redaction.sanitize_audit_details(
        {
            "name": "Pilot",
            "token": "should-not-persist",
            "access_token": "nope",
            "nested": {"password": "hunter2", "ok": "kept"},
            "items": [{"secret": "x", "user_id": "u1"}],
            "Authorization": "Bearer abc",
            "api_key": "k",
            "cookie": "session=1",
        }
    )

    assert cleaned == {
        "name": "Pilot",
        "nested": {"ok": "kept"},
        "items": [{"user_id": "u1"}],
    }


def test_credentials_pasted_into_values_are_redacted() -> None:
    """A token in an innocuous field ("note", "reason") must not survive the sanitizer."""
    cleaned = redaction.sanitize_audit_details(
        {
            "note": "Authorization: Bearer abcdefgh12345678",
            "reason": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlc2ln",
            "key": "sk_live_abcdefgh1234",
            "items": ["token=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlc2ln"],
            "plain": "bearer of good news",
            "number": 3,
        }
    )

    assert cleaned == {
        "note": "Authorization: [redacted:bearer]",
        "reason": "[redacted:jwt]",
        "key": "[redacted:key]",
        "items": ["token=[redacted:jwt]"],
        "plain": "bearer of good news",
        "number": 3,
    }


def test_value_redaction_happens_before_truncation() -> None:
    """Truncating first would leave a partial credential behind."""
    cleaned = redaction.sanitize_audit_details({"note": "Bearer abcdefgh12345678 " + "y" * 300})

    assert "abcdefgh12345678" not in cleaned["note"]
    assert cleaned["note"].startswith("[redacted:bearer]")
    assert cleaned["note"].endswith("[truncated]")


def test_oversized_details_keep_the_correlation_id() -> None:
    """The size fallback must not drop the id that `?request_id=` and the access log rely on."""
    oversized = {f"key{index}": "y" * 190 for index in range(40)}

    with_id = redaction.sanitize_audit_details({**oversized, "request_id": "abc12345def6"})
    assert with_id["truncated"] is True
    assert with_id["request_id"] == "abc12345def6"
    assert with_id["keys"] == sorted({*oversized, "request_id"})
    assert len(with_id) == 3

    without_id = redaction.sanitize_audit_details(oversized)
    assert without_id["truncated"] is True
    assert "request_id" not in without_id
    assert without_id["keys"] == sorted(oversized)


def test_long_values_lists_and_depth_are_truncated() -> None:
    cleaned = redaction.sanitize_audit_details(
        {
            "long": "x" * 500,
            "many": list(range(80)),
            "deep": {"a": {"b": {"c": {"d": "too deep"}}}},
            "bytes": b"binary",
            "number": 3,
            "flag": True,
            "missing": None,
        }
    )

    assert cleaned["long"] == "x" * redaction.MAX_DETAIL_STRING + "[truncated]"
    assert len(cleaned["many"]) == redaction.MAX_DETAIL_ITEMS + 1
    assert cleaned["many"][-1] == "[truncated:items]"
    assert cleaned["deep"]["a"]["b"]["c"] == "[truncated:depth]"
    assert cleaned["bytes"] == "[redacted:bytes]"
    assert cleaned["number"] == 3
    assert cleaned["flag"] is True
    assert cleaned["missing"] is None


def test_oversized_details_keep_only_keys() -> None:
    details = {f"k{index}": "x" * redaction.MAX_DETAIL_STRING for index in range(40)}

    cleaned = redaction.sanitize_audit_details(details)

    assert cleaned == {"truncated": True, "keys": sorted(details)}


def test_details_within_the_size_limit_are_kept() -> None:
    details = {"name": "Pilot", "changed_fields": ["name", "description"]}
    assert redaction.sanitize_audit_details(details) == details


def test_empty_or_non_mapping_details_are_safe() -> None:
    assert redaction.sanitize_audit_details(None) == {}
    assert redaction.sanitize_audit_details({}) == {}
    assert redaction.sanitize_audit_details(["not", "a", "mapping"]) == {
        "value": ["not", "a", "mapping"]
    }


def test_audit_rows_are_sanitized_before_persisting() -> None:
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            user = User(oidc_subject="issuer|auditor", email="auditor@example.test")
            tenant = Tenant(name="Redacted", created_by=uuid4())
            session.add_all([user, tenant])
            await session.flush()

            row = tenant_audit(
                user,
                tenant,
                "tenant.updated",
                {
                    "changed_fields": ["name"],
                    "api_token": "leak-me",
                    "note": "z" * 400,
                },
            )
            session.add(row)
            await session.commit()
            await session.refresh(row)

            assert row.details == {
                "changed_fields": ["name"],
                "note": "z" * redaction.MAX_DETAIL_STRING + "[truncated]",
            }
        await engine.dispose()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "key",
    ["token", "client_secret", "PASSWORD", "authorization", "api-key", "bearer_value"],
)
def test_known_secret_key_shapes_are_dropped(key: str) -> None:
    assert redaction.sanitize_audit_details({key: "value", "keep": 1}) == {"keep": 1}
