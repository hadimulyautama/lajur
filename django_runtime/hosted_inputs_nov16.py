"""Pure preliminary hosted-input parser; intentionally not wired to startup.

Successful parsing does not attest proxy, tenant/RLS, storage or readiness.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import re
from urllib.parse import urlsplit


@dataclass(frozen=True)
class HostedInputs:
    host: str
    origin: str
    database_host: str
    database_port: int
    database_name: str
    database_user: str
    secret_key: str = field(repr=False)
    database_password: str = field(repr=False)
    worker_enabled: bool = False


def parse_inputs(values: Mapping[str, str]) -> HostedInputs:
    # Validate the nonsecret transport description before requesting secrets.
    host = values.get('LAJUR_HOSTED_HOST', '')
    origin = values.get('LAJUR_HOSTED_ORIGIN', '')
    db_host = values.get('LAJUR_HOSTED_DATABASE_HOST', '')
    db_port = values.get('LAJUR_HOSTED_DATABASE_PORT', '')
    db_name = values.get('LAJUR_HOSTED_DATABASE_NAME', '')
    db_user = values.get('LAJUR_HOSTED_DATABASE_USER', '')
    worker = values.get('LAJUR_HOSTED_WORKER', '')
    dns = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+'
    if not re.fullmatch(dns, host) or len(host) > 253:
        raise ValueError('Hosted host configuration invalid')
    parsed = urlsplit(origin)
    if origin != 'https://' + host or parsed.hostname != host:
        raise ValueError('Hosted origin configuration invalid')
    if not re.fullmatch(dns, db_host) or not db_host.endswith('.railway.internal') or len(db_host) > 253:
        raise ValueError('Private database host configuration invalid')
    if not db_port.isascii() or not db_port.isdecimal() or not 1 <= int(db_port) <= 65535:
        raise ValueError('Private database port configuration invalid')
    if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]{0,62}', db_name) or not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]{0,62}', db_user):
        raise ValueError('Private database identity configuration invalid')
    if worker != 'off':
        raise ValueError('Worker must remain off')
    secret = values.get('LAJUR_HOSTED_SECRET_KEY', '')
    password = values.get('LAJUR_HOSTED_DATABASE_PASSWORD', '')
    if len(secret) < 50 or not password:
        raise ValueError('Hosted secret configuration incomplete')
    return HostedInputs(host, origin, db_host, int(db_port), db_name, db_user, secret, password)
