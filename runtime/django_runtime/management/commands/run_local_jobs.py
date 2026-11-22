from __future__ import annotations

import json
from threading import Event
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from django_runtime.local_jobs import run_once, worker_loop


class Command(BaseCommand):
    help = "Execute bounded local synthetic recurring purchase jobs with fresh native authorization."

    def add_arguments(self, parser: Any) -> None:
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--once", action="store_true")
        mode.add_argument("--interval", type=int, help="Local loop interval, 60–3600 seconds.")
        parser.add_argument("--max-cycles", type=int)
        parser.add_argument("--max-companies", type=int, default=100)
        parser.add_argument("--max-jobs", type=int, default=100)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            result: Any
            bounds = {"max_companies": options["max_companies"], "max_jobs": options["max_jobs"]}
            if options["once"]:
                result = run_once(**bounds)
            else:
                result = worker_loop(
                    Event(), interval=options["interval"], max_cycles=options["max_cycles"], **bounds
                )
            self.stdout.write(json.dumps(result, ensure_ascii=False))
        except (ValueError, TypeError) as error:
            raise CommandError(str(error)) from error
        except KeyboardInterrupt:
            self.stdout.write("Runner lokal dihentikan; koneksi pekerjaan sudah ditutup.")
