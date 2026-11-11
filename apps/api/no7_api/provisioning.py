from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.models import AuditLog, Project, ProjectMembership, Tenant, TenantMembership, User
from no7_api.redaction import attach_request_id, sanitize_audit_details

MAX_DISPLAY_NAME_LENGTH = 160
OWNER_GUARD_SAMPLE = 5


def _account_audit(
    actor_user_id: UUID | None,
    action: str,
    user: User,
    details: dict | None = None,
) -> AuditLog:
    """Account-level audit row: no tenant, no project, possibly no signed-in actor."""
    payload = {"email": user.email, "global_role": user.global_role, **(details or {})}
    return AuditLog(
        actor_user_id=actor_user_id,
        tenant_id=None,
        project_id=None,
        action=action,
        resource_type="account",
        resource_id=str(user.id),
        details=sanitize_audit_details(attach_request_id(payload)),
    )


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
    actor_user_id: UUID | None = None,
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
        await session.flush()
        session.add(
            _account_audit(
                actor_user_id,
                "account.provisioned",
                user,
                {"display_name": user.display_name},
            )
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ValueError("user provisioning conflicted with an existing account") from exc
    await session.refresh(user)
    return user


async def resolve_actor_user_id(session: AsyncSession, oidc_subject: str) -> UUID:
    """Resolve an operator's `--actor-subject` to the account that will own the audit row."""
    subject = oidc_subject.strip()
    if not subject:
        raise ValueError("actor subject is required")
    user = await session.scalar(select(User).where(User.oidc_subject == subject))
    if user is None:
        raise ValueError("actor subject is not a provisioned account")
    return user.id


USER_GLOBAL_ROLES = frozenset({"user", "super_admin"})


async def list_users(
    session: AsyncSession,
    *,
    limit: int = 100,
    offset: int = 0,
    global_role: str | None = None,
    is_active: bool | None = None,
) -> list[User]:
    """Read-only inventory of provisioned accounts for operators.

    Ordered by email so repeated listings are stable, and bounded like the API listings so a large
    registry cannot flood an operator's terminal. `global_role` and `is_active` narrow the listing
    the way the member endpoints do, so an operator can find the super administrators or the
    retired accounts without reading the whole registry.
    """
    if not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200")
    if offset < 0:
        raise ValueError("offset must be zero or positive")
    if global_role is not None and global_role not in USER_GLOBAL_ROLES:
        raise ValueError(f"global_role must be one of {sorted(USER_GLOBAL_ROLES)}")
    statement = select(User)
    if global_role is not None:
        statement = statement.where(User.global_role == global_role)
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    statement = statement.order_by(User.email, User.id).limit(limit).offset(offset)
    result = await session.scalars(statement)
    return list(result.all())


async def set_user_active(
    session: AsyncSession,
    *,
    oidc_subject: str,
    is_active: bool,
    actor_user_id: UUID | None = None,
) -> tuple[User, bool]:
    """Activate or deactivate a provisioned account; returns the user and whether it changed.

    Deactivation is reversible: the row, its memberships and its audit history stay intact, so a
    reactivated account returns with exactly the access it had. The last active super admin cannot
    be deactivated, mirroring the last-owner guards on tenant and project membership.
    """
    subject = oidc_subject.strip()
    if not subject:
        raise ValueError("OIDC subject is required")
    user = await session.scalar(select(User).where(User.oidc_subject == subject))
    if user is None:
        raise ValueError("no user is provisioned with that OIDC subject")
    if user.is_active == is_active:
        return user, False
    if not is_active:
        guard = await _owner_guard_message(session, user.id)
        if guard is not None:
            raise ValueError(guard)
    if not is_active and user.global_role == "super_admin":
        if await _active_super_admin_count(session) <= 1:
            raise ValueError("cannot deactivate the last active super administrator")
    user.is_active = is_active
    session.add(
        _account_audit(
            actor_user_id,
            "account.reactivated" if is_active else "account.deactivated",
            user,
        )
    )
    await session.commit()
    await session.refresh(user)
    return user, True


async def _active_super_admin_count(session: AsyncSession) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.global_role == "super_admin", User.is_active.is_(True))
    )
    return count or 0


async def set_user_global_role(
    session: AsyncSession,
    *,
    oidc_subject: str,
    global_role: str,
    actor_user_id: UUID | None = None,
) -> tuple[User, bool]:
    """Promote or demote a provisioned account; returns the user and whether it changed.

    The platform role is the only global power in the system, so demoting the last active super
    administrator is refused for the same reason deactivating it is: nobody could restore it.
    """
    if global_role not in {"user", "super_admin"}:
        raise ValueError("global role is invalid")
    subject = oidc_subject.strip()
    if not subject:
        raise ValueError("OIDC subject is required")
    user = await session.scalar(select(User).where(User.oidc_subject == subject))
    if user is None:
        raise ValueError("no user is provisioned with that OIDC subject")
    if user.global_role == global_role:
        return user, False
    previous_role = user.global_role
    if previous_role == "super_admin" and await _active_super_admin_count(session) <= 1:
        raise ValueError("cannot demote the last active super administrator")
    user.global_role = global_role
    session.add(
        _account_audit(
            actor_user_id,
            "account.global_role_changed",
            user,
            {"previous_global_role": previous_role},
        )
    )
    await session.commit()
    await session.refresh(user)
    return user, True


async def _last_owned_tenants(session: AsyncSession, user_id: UUID) -> list[str]:
    owned = select(TenantMembership.tenant_id).where(
        TenantMembership.user_id == user_id,
        TenantMembership.role == "owner",
        TenantMembership.is_active.is_(True),
    )
    another_owner = (
        select(TenantMembership.tenant_id)
        .join(User, User.id == TenantMembership.user_id)
        .where(
            TenantMembership.tenant_id.in_(owned),
            TenantMembership.user_id != user_id,
            TenantMembership.role == "owner",
            TenantMembership.is_active.is_(True),
            User.is_active.is_(True),
        )
    )
    result = await session.scalars(
        select(Tenant.name)
        .where(Tenant.id.in_(owned), ~Tenant.id.in_(another_owner))
        .order_by(Tenant.name)
    )
    return list(result)


async def _last_owned_projects(session: AsyncSession, user_id: UUID) -> list[str]:
    owned = select(ProjectMembership.project_id).where(
        ProjectMembership.user_id == user_id,
        ProjectMembership.role == "owner",
        ProjectMembership.is_active.is_(True),
    )
    another_owner = (
        select(ProjectMembership.project_id)
        .join(User, User.id == ProjectMembership.user_id)
        .where(
            ProjectMembership.project_id.in_(owned),
            ProjectMembership.user_id != user_id,
            ProjectMembership.role == "owner",
            ProjectMembership.is_active.is_(True),
            User.is_active.is_(True),
        )
    )
    result = await session.scalars(
        select(Project.name)
        .where(Project.id.in_(owned), ~Project.id.in_(another_owner))
        .order_by(Project.name)
    )
    return list(result)


async def _owner_guard_message(session: AsyncSession, user_id: UUID) -> str | None:
    blocked = [f"tenant {name!r}" for name in await _last_owned_tenants(session, user_id)]
    blocked += [f"project {name!r}" for name in await _last_owned_projects(session, user_id)]
    if not blocked:
        return None
    preview = ", ".join(blocked[:OWNER_GUARD_SAMPLE])
    if len(blocked) > OWNER_GUARD_SAMPLE:
        preview += f" and {len(blocked) - OWNER_GUARD_SAMPLE} more"
    return (
        "cannot deactivate a user who is the last active owner of "
        f"{preview}; transfer ownership first"
    )
