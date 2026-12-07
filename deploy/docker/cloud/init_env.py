#!/usr/bin/env python3
"""Create a private, one-time Compose environment file."""

import os
import secrets
import sys
from pathlib import Path


NAMES = (
    "MYSQL_ROOT_PASSWORD",
    "D_DB_PASSWORD",
    "M1_DB_PASSWORD",
    "M2_DB_PASSWORD",
    "M3_DB_PASSWORD",
    "D_SEED_ADMIN_PASSWORD",
    "D_TOKEN",
    "M1_TOKEN",
    "M2_TOKEN",
    "M3_TOKEN",
)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 init_env.py /absolute/path/secrets.env", file=sys.stderr)
        return 2

    target = Path(sys.argv[1]).expanduser()
    if not target.is_absolute():
        print("Use an absolute path outside the repository.", file=sys.stderr)
        return 2
    if target.resolve(strict=False).is_relative_to(Path(__file__).resolve().parents[3]):
        print("Keep the environment file outside the repository.", file=sys.stderr)
        return 2

    values = {name: secrets.token_hex(24) for name in NAMES}
    lines = "".join(f"{name}={value}\n" for name, value in values.items())
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print(f"File already exists: {target}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Cannot create environment file: {error}", file=sys.stderr)
        return 1

    try:
        with os.fdopen(fd, "w", encoding="ascii") as file:
            file.write(lines)
        os.chmod(target, 0o600)
    except OSError:
        target.unlink(missing_ok=True)
        raise

    print(f"Created private environment file: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
