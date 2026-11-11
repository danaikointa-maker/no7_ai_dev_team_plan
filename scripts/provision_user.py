#!/usr/bin/env python3
"""Operator-only account provisioning. Never accepts or prints a bearer token."""

import argparse
import asyncio
import json

from no7_api.auth import oidc_is_configured
from no7_api.database import database_is_configured, get_engine, get_session_factory
from no7_api.provisioning import provision_user, set_user_active
from no7_api.settings import get_settings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Provision an OIDC subject into the No7 user registry"
    )
    parser.add_argument(
        "--subject",
        required=True,
        help="Exact OIDC sub claim from the trusted IdP",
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
    args = parser.parse_args()
    if not args.deactivate and not args.reactivate and not (args.email and args.display_name):
        parser.error("--email and --display-name are required to provision a new account")
    return args


async def run() -> None:
    args = parse_args()
    settings = get_settings()
    if not oidc_is_configured(settings):
        raise SystemExit("OIDC HTTPS issuer, audience, and JWKS settings must be configured first")
    if not database_is_configured():
        raise SystemExit("Database settings are missing")

    if args.deactivate or args.reactivate:
        async with get_session_factory()() as session:
            user, changed = await set_user_active(
                session,
                oidc_subject=args.subject,
                is_active=args.reactivate,
            )
        payload = {
            "id": str(user.id),
            "email": user.email,
            "global_role": user.global_role,
            "is_active": user.is_active,
            "changed": changed,
        }
    else:
        async with get_session_factory()() as session:
            user = await provision_user(
                session,
                oidc_subject=args.subject,
                email=args.email,
                display_name=args.display_name,
                global_role="super_admin" if args.super_admin else "user",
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
