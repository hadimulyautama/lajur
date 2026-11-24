"""Verify a pinned disposable target receipt against the same local DB session.

This is an observation gate, not an installer and not authority to write.
All pins are release-owned placeholders; request input and environment never
choose a trusted receipt, service, volume, deployment, image or cluster ID.
"""
import hashlib
import hmac
import json
import os
import re
import time
from dataclasses import dataclass
import disposable_target as target

TRUSTED_RECEIPT_SHA256 = None
DEPLOYMENT_ID = None
VOLUME_ID = None
IMAGE_SHA256 = None
SYSTEM_IDENTIFIER = None
_MAX_AGE = 300
_KEYS = frozenset(('version','purpose','project','environment','service','deployment',
                   'volume_id','volume_name','mount','image_sha256','public_domains',
                   'tcp_proxies','system_identifier','issued_at','expires_at'))

@dataclass(frozen=True)
class BindingObservation:
    metadata_matches: bool
    cluster_matches: bool
    install_authorized: bool = False


def _object(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError('pilot target binding unavailable')
        out[key]=value
    return out


def _check_receipt(raw, now):
    if (type(raw) is not bytes or not 0<len(raw)<=8192 or
        type(TRUSTED_RECEIPT_SHA256) is not str or not re.fullmatch(r'[0-9a-f]{64}',TRUSTED_RECEIPT_SHA256) or
        not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),TRUSTED_RECEIPT_SHA256)):
        raise ValueError('pilot target binding unavailable')
    try:
        doc=json.loads(raw.decode('utf-8'),object_pairs_hook=_object)
    except (ValueError,UnicodeError,TypeError):raise ValueError('pilot target binding unavailable') from None
    pins=(target.PROJECT,target.ENVIRONMENT,target.SERVICE,target.VOLUME,DEPLOYMENT_ID,VOLUME_ID,IMAGE_SHA256,SYSTEM_IDENTIFIER)
    if any(type(value) is not str or not value for value in pins):raise ValueError('pilot target binding unavailable')
    if not re.fullmatch(r'[0-9a-f]{64}',IMAGE_SHA256) or not re.fullmatch(r'[1-9][0-9]{0,19}',SYSTEM_IDENTIFIER):raise ValueError('pilot target binding unavailable')
    if (type(doc) is not dict or set(doc)!=_KEYS or type(doc['version']) is not int or doc['version']!=1 or
        doc['purpose']!='lajur-disposable-pilot-target-v1' or
        (doc['project'],doc['environment'],doc['service'],doc['volume_name'],doc['deployment'],doc['volume_id'],doc['image_sha256'],doc['system_identifier'])!=pins or
        doc['mount']!='/var/lib/postgresql' or type(doc['public_domains']) is not int or doc['public_domains']!=0 or
        type(doc['tcp_proxies']) is not int or doc['tcp_proxies']!=0 or type(now) is not int or
        type(doc['issued_at']) is not int or type(doc['expires_at']) is not int or
        not doc['issued_at']<=now<doc['expires_at'] or not 0<doc['expires_at']-doc['issued_at']<=_MAX_AGE):
        raise ValueError('pilot target binding unavailable')
    return doc


def verify_on_same_session(connection, receipt):
    """Check exact pinned metadata and cluster identity without making writes.

    Caller must already hold a transaction on the admin Unix-socket session.
    The result is never sufficient to authorize an installer or TLS listener.
    """
    import psycopg
    from psycopg.pq import TransactionStatus
    doc=_check_receipt(receipt,int(time.time()))
    target._validate_environment(os.environ)
    if (not isinstance(connection,psycopg.Connection) or connection.info.host!=target.SOCKET or
        connection.info.port!=5432 or connection.info.transaction_status!=TransactionStatus.INTRANS):
        raise ValueError('pilot target binding unavailable')
    try:
        row=connection.execute('''SELECT current_database(),session_user,current_user,
          inet_server_addr() IS NULL,current_setting('server_version_num'),current_setting('listen_addresses'),
          current_setting('data_directory'),(SELECT system_identifier::text FROM pg_catalog.pg_control_system()),
          (SELECT count(*) FROM pg_catalog.pg_database WHERE datname NOT IN ('postgres','template0','template1')),
          (SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\\_%' ESCAPE '\\'),
          (SELECT count(*) FROM pg_catalog.pg_namespace WHERE nspname NOT IN ('public','information_schema') AND nspname NOT LIKE 'pg\\_%' ESCAPE '\\'),
          (SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')),
          (SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public')''').fetchone()
        if tuple(row or ())!=('postgres','postgres','postgres',True,'180007','',target.PGDATA,doc['system_identifier'],0,0,0,0,0):
            raise ValueError
        return BindingObservation(True,True)
    except Exception:raise ValueError('pilot target binding unavailable') from None
