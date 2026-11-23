"""Match the authenticated identity connection to the pinned registry target."""
from hashlib import sha256
import os
from pathlib import Path
import stat
from django.db import connections


def verify_identity_registry(registry):
    connection = connections['default']
    config = connection.settings_dict
    target = registry.target
    options = config.get('OPTIONS') or {}
    if (config.get('ENGINE') != 'django.db.backends.postgresql'
        or config.get('HOST') != target.host or str(config.get('PORT')) != str(target.port)
        or config.get('NAME') != target.database or config.get('USER') != registry.identity_role
        or options.get('sslmode') != 'verify-full'
        or options.get('options') != '-c search_path=lajur_identity,pg_catalog'):
        raise ValueError('Identity target unavailable')
    ca = Path(options.get('sslrootcert', ''))
    # The release materializer creates a private copy of the signed CA, while
    # Django may be configured with its own immutable copy. Their locations
    # need not match; their bytes must match the pinned signed fingerprint.
    if not ca.is_absolute():
        raise ValueError('Identity target unavailable')
    fd = os.open(ca, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022:
            raise ValueError('Identity target unavailable')
        with os.fdopen(fd, 'rb') as source:
            fd = -1
            data = source.read(1024 * 1024 + 1)
    finally:
        if fd != -1:
            os.close(fd)
    if not data or len(data) > 1024 * 1024 or sha256(data).hexdigest() != target.ca_sha256:
        raise ValueError('Identity target unavailable')
    connection.ensure_connection()
    if getattr(getattr(connection.connection, 'pgconn', None), 'ssl_in_use', False) is not True:
        raise ValueError('Identity target unavailable')
    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database(),session_user,current_user,pg_catalog.current_schemas(false), r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole FROM pg_catalog.pg_roles r WHERE r.rolname=current_user')
        row = cursor.fetchone()
    if (not row or tuple(row[:3]) != (target.database, registry.identity_role, registry.identity_role)
        or row[3] != ['lajur_identity', 'pg_catalog'] or tuple(row[4:]) != (False, False, False, False)):
        raise ValueError('Identity target unavailable')
