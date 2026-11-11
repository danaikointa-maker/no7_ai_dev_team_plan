from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.models import User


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
    address = email.strip().lower()
    if not subject or len(subject) > 255:
        raise ValueError("OIDC subject must be 1–255 characters")
    if not address or len(address) > 320 or address.count("@") != 1:
        raise ValueError("email address is invalid")
    if global_role not in {"user", "super_admin"}:
        raise ValueError("global role is invalid")
    display_name = display_name.strip() if display_name else None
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
