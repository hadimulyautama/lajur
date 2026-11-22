"""Remove API query strings from local HTTP access logs, including rejected URLs."""

from __future__ import annotations

import logging
import re


class APIQueryRedaction(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        pattern = r"(/(?:api/v1(?:/[^?\s]*)?|settings/api))\?[^\s]*"
        if isinstance(record.args, tuple):
            record.args = tuple(
                re.sub(pattern, r"\1?[redacted]", value) if isinstance(value, str) else value
                for value in record.args
            )
        if isinstance(record.msg, str):
            record.msg = re.sub(pattern, r"\1?[redacted]", record.msg)
        return True
