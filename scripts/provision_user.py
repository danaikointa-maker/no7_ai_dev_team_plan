#!/usr/bin/env python3
"""Operator-only account provisioning. Never accepts or prints a bearer token."""

import argparse
import asyncio
import json

from no7_api.auth import oidc_is_configured
from no7_api.database import database_is_configured, get_engine, get_session_factory
from no7_api.provisioning import (
    list_users,
    provision_user,
    resolve_actor_user_id,
    set_user_active,
    set_user_global_role,
)
from no7_api.settings import get_settings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Provision an OIDC subject into the No7 user registry"
    )
    parser.add_argument(
        "--subject",
        help="Exact OIDC sub claim from the trusted IdP; required for every mode except --list",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List provisioned accounts (read-only, needs only the database) and exit",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum accounts returned by --list (1-200, default 100)",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Skip this many accounts before listing",
    )
    parser.add_argument(
        "--role",
        choices=("user", "super_admin"),
        help="With --list: only accounts holding this platform role",
    )
    parser.add_argument(
        "--inactive",
        action="store_true",
        help="With --list: only deactivated accounts",
    )
    parser.add_argument(
        "--email",
        help="Verified email address from the IdP; required when provisioning a new account",
    )
    parser.add_argument(
        "--display-name",
        help="Operator-friendly name; required when provisioning a new account",
    )
    parser.add_argument(
        "--actor-subject",
        help=(
            "OIDC subject of the operator performing this change; attributed in the account audit "
            "row. Without it the row records no actor."
        ),
    )
    parser.add_argument(
        "--super-admin",
        action="store_true",
        help="Grant global super-admin access; use only for an explicitly approved operator",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--deactivate",
        action="store_true",
        help="Deactivate an existing account by --subject; memberships and history are kept",
    )
    mode.add_argument(
        "--reactivate",
        action="store_true",
        help="Reactivate a previously deactivated account by --subject",
    )
    mode.add_argument(
        "--promote",
        action="store_true",
        help="Grant platform super-admin access to an existing account by --subject",
    )
    mode.add_argument(
        "--demote",
        action="store_true",
        help="Remove platform super-admin access from an existing account by --subject",
    )
    args = parser.parse_args()
    if args.list:
        conflicts = [
            flag
            for flag, value in (
                ("--subject", args.subject),
                ("--email", args.email),
                ("--display-name", args.display_name),
                ("--super-admin", args.super_admin),
                ("--actor-subject", args.actor_subject),
                ("--deactivate", args.deactivate),
                ("--reactivate", args.reactivate),
                ("--promote", args.promote),
                ("--demote", args.demote),
            )
            if value
        ]
        if conflicts:
            parser.error(f"--list cannot be combined with {', '.join(conflicts)}")
        if not 1 <= args.limit <= 200:
            parser.error("--limit must be between 1 and 200")
        if args.offset < 0:
            parser.error("--offset must be zero or positive")
        return args
    if args.role or args.inactive:
        parser.error("--role and --inactive only apply to --list")
    if not args.subject:
        parser.error("--subject is required unless --list is used")
    if args.super_admin and (args.promote or args.demote):
        parser.error("--super-admin applies to a new account; use --promote/--demote instead")
    if (
        not args.deactivate
        and not args.reactivate
        and not args.promote
        and not args.demote
        and not (args.email and args.display_name)
    ):
        parser.error("--email and --display-name are required to provision a new account")
    return args


async def _actor(session, actor_subject: str | None):
    if not actor_subject:
        return None
    try:
        return await resolve_actor_user_id(session, actor_subject)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


async def run() -> None:
    args = parse_args()
    if not database_is_configured():
        raise SystemExit("Database settings are missing")
    if args.list:
        # The inventory is a database read: it must stay usable while the IdP is misconfigured.
        async with get_session_factory()() as session:
            accounts = await list_users(
                session,
                limit=args.limit,
                offset=args.offset,
                global_role=args.role,
                is_active=False if args.inactive else None,
            )
        print(
            json.dumps(
                [
                    {
                        "id": str(account.id),
                        "email": account.email,
                        "display_name": account.display_name,
                        "global_role": account.global_role,
                        "is_active": account.is_active,
                    }
                    for account in accounts
                ]
            )
        )
        await get_engine().dispose()
        return

    if args.promote or args.demote:
        async with get_session_factory()() as session:
            actor_user_id = await _actor(session, args.actor_subject)
            user, changed = await set_user_global_role(
                session,
                oidc_subject=args.subject,
                global_role="super_admin" if args.promote else "user",
                actor_user_id=actor_user_id,
            )
        payload = {
            "id": str(user.id),
            "email": user.email,
            "global_role": user.global_role,
            "is_active": user.is_active,
            "changed": changed,
        }
    elif args.deactivate or args.reactivate:
        async with get_session_factory()() as session:
            actor_user_id = await _actor(session, args.actor_subject)
            user, changed = await set_user_active(
                session,
                oidc_subject=args.subject,
                is_active=args.reactivate,
                actor_user_id=actor_user_id,
            )
        payload = {
            "id": str(user.id),
            "email": user.email,
            "global_role": user.global_role,
            "is_active": user.is_active,
            "changed": changed,
        }
    else:
        # Only creating an account depends on the IdP: the subject comes from the issuer we trust.
        settings = get_settings()
        if not oidc_is_configured(settings):
            raise SystemExit(
                "OIDC HTTPS issuer, audience, and JWKS settings must be configured first"
            )
        async with get_session_factory()() as session:
            actor_user_id = await _actor(session, args.actor_subject)
            user = await provision_user(
                session,
                oidc_subject=args.subject,
                email=args.email,
                display_name=args.display_name,
                global_role="super_admin" if args.super_admin else "user",
                actor_user_id=actor_user_id,
            )
        payload = {
            "id": str(user.id),
            "email": user.email,
            "global_role": user.global_role,
            "is_active": user.is_active,
        }
    print(json.dumps(payload))
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(run())
