#!/usr/bin/env python3
"""Native management entrypoint; its unit-test command always uses disposable state."""

from __future__ import annotations

import os
import sys
from tempfile import TemporaryDirectory


def _execute() -> None:
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        # Configure BEFORE importing Django/settings. Inherited canonical state or
        # identity DSNs must never turn fixture tests into a production DB action.
        with TemporaryDirectory(prefix="lajur-native-unit-") as directory:
            os.environ["LAJUR_DJANGO_STATE_DIR"] = directory
            os.environ.pop("LAJUR_IDENTITY_DATABASE_URL", None)
            os.environ["LAJUR_DJANGO_TESTING"] = "1"
            os.environ["DJANGO_SETTINGS_MODULE"] = "django_runtime.settings"
            if any(argument.startswith("--settings") for argument in sys.argv[2:]):
                raise SystemExit(
                    "Unit native memakai settings fixture tetap; PostgreSQL diuji melalui harness integrasi terpisah."
                )
            print(
                "Native unit tests: isolated temporary SQLite identity + company fixtures; canonical state untouched.",
                flush=True,
            )
            _execute()
        return
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "django_runtime.settings")
    _execute()


if __name__ == "__main__":
    main()
