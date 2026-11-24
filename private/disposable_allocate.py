"""Disposable-only allocation; fail closed until release-owned pins are set.

Uses the existing signed registry, observed platform-receipt digest and the
same local PostgreSQL admin session. No backups, network or live DB changes
are performed by importing this module. CREATE DATABASE cannot be rolled back:
partial role/database state is left intact and the existing allocator checks
markers before allowing a retry. It is never automatically deleted.
"""
import os
import hashlib
import hmac
import re
import pwd
import psycopg
import allocate_qa
import disposable_binding
import disposable_target

# Installed by a release owner after an independent target review, never from env.
APPROVED_INSTALL_RECEIPT_SHA256 = None


def _check_install_approval(receipt):
    pin=APPROVED_INSTALL_RECEIPT_SHA256
    if (type(receipt) is not bytes or type(pin) is not str or not re.fullmatch(r'[0-9a-f]{64}',pin)
        or not hmac.compare_digest(hashlib.sha256(receipt).hexdigest(),pin)):
        raise ValueError('disposable allocation unavailable')


def allocate(receipt,context=None):
    """Allocate only after exact target binding; receipt is not a runtime pin."""
    from manual_pilot_trusted_source import load_server_registry, _assert_qa_registry
    if context is None:_check_install_approval(receipt)
    else:
        from dedicated_install_context import DedicatedContext
        if type(context) is not DedicatedContext:raise ValueError('dedicated allocation unavailable')
        context.recheck(receipt)
    # This entrypoint must run inside the DB container as its postgres user.
    if os.geteuid()!=pwd.getpwnam('postgres').pw_uid:
        raise ValueError('disposable allocation unavailable')
    if context is None:
        registry=load_server_registry()
        _assert_qa_registry(registry)
    else:
        registry=context.registry
        context.roles_for(registry)
    with psycopg.connect(host=disposable_target.SOCKET,port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as admin:
        if not admin.autocommit or admin.info.host!=disposable_target.SOCKET or admin.info.port!=5432:
            raise ValueError('disposable allocation unavailable')
        # Same session-level lock is used by the allocator; it is reentrant.
        if admin.execute('SELECT pg_catalog.pg_try_advisory_lock(%s)',(allocate_qa.LOCK_ID,)).fetchone()!=(True,):
            raise ValueError('disposable allocation unavailable')
        try:
            with admin.transaction():
                admin.execute('SET TRANSACTION READ ONLY')
                if context is None:
                    observed=disposable_binding.verify_on_same_session(admin,receipt)
                    if not observed.metadata_matches or not observed.cluster_matches:
                        raise ValueError('disposable allocation unavailable')
                else:context.check_session(admin,receipt,empty=True)
            if context is None:_check_install_approval(receipt)
            else:context.recheck(receipt)
            # The allocator rechecks database/role collisions and CONNECT ACLs
            # immediately before its first DDL while retaining the session lock.
            def open_target():
                return psycopg.connect(host=disposable_target.SOCKET,port=5432,dbname=allocate_qa.DATABASE,user='postgres',autocommit=True,connect_timeout=3)
            if context is None:allocate_qa._allocate_verified(registry,admin,open_target)
            else:allocate_qa._allocate_verified(registry,admin,open_target,context)
        finally:
            admin.execute('SELECT pg_catalog.pg_advisory_unlock(%s)',(allocate_qa.LOCK_ID,))
