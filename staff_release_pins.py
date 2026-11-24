"""Bake independently verified public pins into the disposable web image.

This build step accepts no passwords, tokens, private keys, or runtime DSNs.
Missing or malformed public input stops the image build; it never creates a
permissive runtime fallback. Persistent release pins are intentionally untouched.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
from uuid import UUID

_FIELDS = frozenset(('target_id', 'receipt_sha256', 'ca_sha256', 'project',
    'environment', 'service', 'deployment', 'volume_name', 'volume_id',
    'image_sha256', 'system_identifier', 'database_host', 'config_key_sha256',
    'openssl_sha256'))
_UUID = ('target_id', 'project', 'environment', 'service', 'deployment', 'volume_id')
_HASH = ('receipt_sha256', 'ca_sha256', 'image_sha256', 'config_key_sha256', 'openssl_sha256')


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value: raise ValueError('public release inputs unavailable')
        value[key] = item
    return value


def parse(encoded):
    try:
        if type(encoded) is not str or not 1 <= len(encoded) <= 8192: raise ValueError
        raw = base64.b64decode(encoded.encode('ascii'), validate=True)
        doc = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique,
                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        if type(doc) is not dict or set(doc) != _FIELDS or any(type(x) is not str for x in doc.values()): raise ValueError
        for name in _UUID:
            if str(UUID(doc[name])) != doc[name]: raise ValueError
        for name in _HASH:
            if not re.fullmatch(r'[0-9a-f]{64}', doc[name]): raise ValueError
        if not re.fullmatch(r'[1-9][0-9]{0,19}', doc['system_identifier']): raise ValueError
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}', doc['volume_name']): raise ValueError
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.railway\.internal', doc['database_host']): raise ValueError
        return doc
    except (ValueError, UnicodeError, TypeError, KeyError):
        raise ValueError('public release inputs unavailable') from None


def _replace_once(source, old, new):
    if source.count(old) != 1: raise ValueError('public release source unavailable')
    return source.replace(old, new, 1)


def render(doc, files, openssl_sha256):
    if not re.fullmatch(r'[0-9a-f]{64}', openssl_sha256) or doc['openssl_sha256'] != openssl_sha256:
        raise ValueError('public executable pin unavailable')
    staff = files['staff_disposable_anchor.py']
    fields = ('target_id', 'receipt_sha256', 'ca_sha256', 'project', 'environment',
              'service', 'deployment', 'volume_name', 'volume_id', 'image_sha256', 'system_identifier')
    for name in fields:
        staff = _replace_once(staff, name.upper() + ' = None', name.upper() + ' = ' + repr(doc[name]))
    source = files['runtime/manual_pilot_trusted_source.py']
    source = _replace_once(source, '_QA_HOST=None', '_QA_HOST=' + repr(doc['database_host']))
    source = _replace_once(source, '_QA_CA_SHA256=None', '_QA_CA_SHA256=' + repr(doc['ca_sha256']))
    pins = files['runtime/deployment_trust_anchor.py']
    pins = _replace_once(pins, 'CONFIG_KEY_SHA256=None', 'CONFIG_KEY_SHA256=' + repr(doc['config_key_sha256']))
    pins = _replace_once(pins, 'OPENSSL_SHA256=None', 'OPENSSL_SHA256=' + repr(doc['openssl_sha256']))
    return {'staff_disposable_anchor.py': staff, 'runtime/manual_pilot_trusted_source.py': source,
            'runtime/deployment_trust_anchor.py': pins}


def main():
    root = Path('/build')
    try:
        doc = parse(os.environ.get('LAJUR_PUBLIC_RELEASE_B64'))
        paths = ('staff_disposable_anchor.py', 'runtime/manual_pilot_trusted_source.py', 'runtime/deployment_trust_anchor.py')
        files = {name: (root / name).read_text() for name in paths}
        openssl = Path('/usr/bin/openssl')
        if openssl.is_symlink() or not openssl.is_file(): raise ValueError
        output = render(doc, files, hashlib.sha256(openssl.read_bytes()).hexdigest())
        for name, source in output.items():
            (root / name).write_text(source)
    except Exception:
        raise SystemExit('public release inputs unavailable') from None


if __name__ == '__main__': main()
