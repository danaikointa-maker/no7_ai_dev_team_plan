from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.models import User

MAX_DISPLAY_NAME_LENGTH = 160


def _validated_email(value: str) -> str:
    address = value.strip().lower()
    if not address or len(address) > 320 or address.count("@") != 1:
        raise ValueError("email address is invalid")
    local, _, domain = address.partition("@")
    if not local or not domain or any(character.isspace() for character in address):
        raise ValueError("email address is invalid")
    # Tolerate single-label domains, but never empty labels such as "user@.test" or "user@test.".
    if domain.startswith(".") or domain.endswith(".") or ".." in domain:
        raise ValueError("email address is invalid")
    return address


def _validated_display_name(value: str | None) -> str | None:
    if not value:
        return None
    name = value.strip()
    if not name:
        return None
    if len(name) > MAX_DISPLAY_NAME_LENGTH:
        raise ValueError(f"display name must be at most {MAX_DISPLAY_NAME_LENGTH} characters")
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise ValueError("display name must not contain control characters")
    return name


async def provision_user(
    session: AsyncSession,
    *,
    oidc_subject: str,
    email: str,
    display_name: str | None = None,
    global_role: str = "user",
) -> User:
    if oidc_subject != oidc_subject.strip():
        raise ValueError("OIDC subject must not have leading or trailing whitespace")
    subject = oidc_subject
    if not subject or len(subject) > 255:
        raise ValueError("OIDC subject must be 1–255 characters")
    address = _validated_email(email)
    if global_role not in {"user", "super_admin"}:
        raise ValueError("global role is invalid")
    display_name = _validated_display_name(display_name)
    if global_role == "super_admin" and not display_name:
        raise ValueError("super-admin provisioning requires an operator-supplied display name")

    existing = await session.execute(
        select(User).where(or_(User.oidc_subject == subject, User.email == address))
    )
    if existing.scalars().first() is not None:
        raise ValueError("a user with this OIDC subject or email already exists")

    user = User(
        oidc_subject=subject,
        email=address,
        display_name=display_name,
        global_role=global_role,
        is_active=True,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ValueError("user provisioning conflicted with an existing account") from exc
    await session.refresh(user)
    return user
