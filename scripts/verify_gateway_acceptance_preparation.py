"""Read-only verifier for a blocked U9 gateway-acceptance preparation record.

The verifier checks a U9 JSON contract and compares its runtime/route digest
binding with one validated local runtime profile. It never starts Caddy, Kanbo,
Lamplark, No7 API, cloudflared, a shell, browser, worker, source import,
network listener, certificate change, release, deployment, notification, or
external access. A successful result remains blocked and is not host acceptance.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIRECTORY = Path(__file__).resolve().parent
API_ROOT = REPOSITORY_ROOT / "apps" / "api"
MAX_PREPARATION_BYTES = 128 * 1024

for import_root in (SCRIPT_DIRECTORY, API_ROOT):
    import_root_text = str(import_root)
    if import_root_text not in sys.path:
        sys.path.insert(0, import_root_text)

# The local application/script imports need the repository-relative roots above.
from jsonschema.exceptions import ValidationError  # noqa: E402
from no7_api.contracts import validate_unified_gateway_acceptance_preparation  # noqa: E402
from no7_api.unified_gateway_acceptance_preparation import (  # noqa: E402
    UnifiedGatewayAcceptancePreparationError,
)
from runtime_config import (  # noqa: E402
    RuntimeConfigError,
    load_runtime_config,
    validate_unified_gateway_preparation_runtime_binding,
)


class GatewayAcceptanceVerificationError(ValueError):
    """A U9 preparation file cannot safely be read or compared."""


def _same_file(left: os.stat_result, right: os.stat_result) -> bool:
    """Compare file identities without resolving a path that could be replaced."""

    return left.st_dev == right.st_dev and left.st_ino == right.st_ino


def _read_bounded_regular_file(path: Path) -> bytes:
    """Read one bounded regular-file snapshot after an identity check."""

    candidate = path.expanduser()
    try:
        path_stat = candidate.lstat()
    except OSError as error:
        raise GatewayAcceptanceVerificationError(
            "preparation file must be an existing regular file"
        ) from error
    if not stat.S_ISREG(path_stat.st_mode):
        raise GatewayAcceptanceVerificationError(
            "preparation file must be an existing regular file"
        )

    flags = os.O_RDONLY
    if os.name != "nt":
        flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(candidate, flags)
    except OSError as error:
        raise GatewayAcceptanceVerificationError(
            "preparation file must be an existing regular file"
        ) from error

    try:
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = -1
            opened_stat = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened_stat.st_mode) or not _same_file(path_stat, opened_stat):
                raise GatewayAcceptanceVerificationError(
                    "preparation file changed while it was being opened"
                )
            if not 1 <= opened_stat.st_size <= MAX_PREPARATION_BYTES:
                raise GatewayAcceptanceVerificationError(
                    f"preparation file must contain 1 to {MAX_PREPARATION_BYTES} bytes"
                )
            contents = stream.read(MAX_PREPARATION_BYTES + 1)
            closed_stat = os.fstat(stream.fileno())
    except OSError as error:
        raise GatewayAcceptanceVerificationError(
            "preparation file could not be read safely"
        ) from error
    finally:
        if descriptor != -1:
            os.close(descriptor)

    if len(contents) != opened_stat.st_size or closed_stat.st_size != opened_stat.st_size:
        raise GatewayAcceptanceVerificationError("preparation file changed while it was being read")
    return contents


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object only when every key occurs exactly once."""

    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise GatewayAcceptanceVerificationError(
                "preparation file must not contain duplicate JSON object keys"
            )
        result[key] = value
    return result


def _reject_non_standard_json_constant(_: str) -> None:
    """Reject NaN and Infinity, which Python accepts but strict JSON does not."""

    raise GatewayAcceptanceVerificationError("preparation file must contain strict JSON")


def load_gateway_acceptance_preparation(path: Path) -> dict[str, Any]:
    """Read one bounded, regular, strict JSON U9 record after an identity check."""

    try:
        loaded = json.loads(
            _read_bounded_regular_file(path).decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_non_standard_json_constant,
        )
    except GatewayAcceptanceVerificationError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise GatewayAcceptanceVerificationError(
            "preparation file is not valid UTF-8 JSON"
        ) from error
    if not isinstance(loaded, dict):
        raise GatewayAcceptanceVerificationError("preparation file must contain a JSON object")
    return loaded


def verify_gateway_acceptance_preparation(
    config_path: Path, environment: str, preparation_path: Path
) -> dict[str, str | bool]:
    """Validate a blocked plan and compare only its non-secret runtime binding.

    This does not verify the release/source/license/host evidence references;
    those remain manual Owner/Admin evidence obligations. It only proves that a
    syntactically valid blocked U9 plan refers to the selected current runtime
    profile and fixed route manifest.
    """

    config = load_runtime_config(config_path)
    preparation = load_gateway_acceptance_preparation(preparation_path)
    validate_unified_gateway_acceptance_preparation(preparation)
    validate_unified_gateway_preparation_runtime_binding(config, environment, preparation)
    return {
        "admission_state": "blocked_pending_owner_and_host_evidence",
        "binding_state": "matches_validated_runtime_and_route_manifest",
        "environment": environment,
        "external_access_enabled": False,
        "host_acceptance": "not_granted",
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=REPOSITORY_ROOT / "config" / "runtime.local.json",
        help="validated runtime JSON file; it is read only",
    )
    parser.add_argument(
        "--environment",
        choices=("development", "staging", "production"),
        default="development",
    )
    parser.add_argument(
        "--preparation",
        type=Path,
        required=True,
        help="bounded U9 JSON preparation record; it is read only",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = verify_gateway_acceptance_preparation(
            args.config, args.environment, args.preparation
        )
    except (
        GatewayAcceptanceVerificationError,
        RuntimeConfigError,
        UnifiedGatewayAcceptancePreparationError,
        ValidationError,
    ) as error:
        print(f"gateway-acceptance-verify: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
