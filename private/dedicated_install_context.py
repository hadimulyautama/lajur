"""Explicit verified target context for a dedicated disposable installer.

Not a replacement for existing persistent approval or socket/ACL guards.
Each phase must create a fresh context and separately validate database state.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import private_preflight as preflight
from dedicated_release_attestation import load
from railway_runtime_materializer import materialize
from operator_registry import load_signed_registry
from standalone_target_registry import _validate as validate_target
from verified_standalone import _validate as validate_registry

@dataclass(frozen=True)
class DedicatedContext:
    target: object
    registry: object
    values: dict

    def recheck(self,receipt):
        current=load(self.values)
        if current!=self.target or type(receipt) is not bytes or receipt!=current.receipt:
            raise ValueError('dedicated context unavailable')
        return current

    def check_session(self,connection,receipt,*,empty):
        from psycopg import Connection
        from psycopg.pq import TransactionStatus
        from dedicated_release_attestation import _check_session
        target=self.recheck(receipt)
        if empty:
            _check_session(connection,target)
        else:
            if (not isinstance(connection,Connection) or connection.info.host!='/var/run/postgresql'
                or connection.info.port!=5432 or connection.info.transaction_status!=TransactionStatus.INTRANS):
                raise ValueError('dedicated session unavailable')
            row=connection.execute("""SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,
              current_setting('server_version_num'),current_setting('listen_addresses'),current_setting('data_directory'),
              (SELECT system_identifier::text FROM pg_catalog.pg_control_system()),current_setting('transaction_read_only')""").fetchone()
            if tuple(row or ())!=('postgres','postgres','postgres',True,'180007','',
                                  '/var/lib/postgresql/18/docker',target.system_identifier,'on'):
                raise ValueError('dedicated session unavailable')
            self.recheck(receipt)
        return target

    def roles_for(self,registry):
        self.recheck(self.target.receipt)
        if registry is not self.registry:raise ValueError('dedicated registry unavailable')
        validate_registry(registry);validate_target(registry.target)
        if (getattr(registry,'reader_bindings',()) or registry.target.host!=self.target.host
            or registry.target.ca_sha256!=self.target.ca_sha256 or registry.target.port!=5432
            or registry.target.database!=preflight.DATABASE or registry.identity_role!='lajur_identity_web'):
            raise ValueError('dedicated role scope unavailable')
        bindings=registry.bindings
        if len(bindings)!=2 or len({b.actor for b in bindings})!=2 or len({b.company for b in bindings})!=2:
            raise ValueError('dedicated role scope unavailable')
        roles=(registry.identity_role,*(b.role for b in bindings))
        if len(set(roles))!=3 or any(not isinstance(r,str) or not preflight.NAME.fullmatch(r) or r in preflight.RESERVED for r in roles):
            raise ValueError('dedicated role scope unavailable')
        return roles


@contextmanager
def open_context(values):
    if type(values) is not dict:raise ValueError('dedicated context unavailable')
    target=load(values)
    state=materialize(values)
    try:
        registry=load_signed_registry(config_root=state.config,secrets_root=state.secrets,owner_uid=state.owner,
            service_group=state.group,config_key_sha256=target.config_key_sha256,openssl_sha256=target.openssl_sha256)
        context=DedicatedContext(target,registry,dict(values))
        context.roles_for(registry)
        yield context
    finally:
        state.cleanup()


def roles(registry,context=None):
    if context is None:return preflight._roles(registry)
    if type(context) is not DedicatedContext:raise ValueError('dedicated role scope unavailable')
    return context.roles_for(registry)
