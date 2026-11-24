"""Read-only, externally anchored disposable-target attestation.

The anchor is installed by a trusted operator *after* the image is built, in
an immutable root-owned directory. It is not accepted from Railway variables
or an HTTP request. The issuer must independently observe Railway; a signature
is evidence of the issuer's statement, not a Railway platform signature.
This module does not grant authority, modify the installer, or perform DDL.
"""
from dataclasses import dataclass
import re
import time
from deployment_evidence import _json, _keys, _read, _verify_signature

ROOT = '/run/lajur-release'
HEX = re.compile(r'[0-9a-f]{64}\Z')
ID = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}\Z')
HOST = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.railway\.internal\Z')
ANCHOR_KEYS = ('version','project','environment','service','volume_name','volume_id',
               'image_sha256','target_host','ca_sha256','signer_sha256','config_key_sha256','openssl_sha256')
RECEIPT_KEYS = ('version','purpose','project','environment','service','deployment',
                'volume_name','volume_id','mount','image_sha256','public_domains',
                'tcp_proxies','system_identifier','issued_at','expires_at')

@dataclass(frozen=True)
class VerifiedTarget:
    project: str
    environment: str
    service: str
    deployment: str
    volume_name: str
    volume_id: str
    image_sha256: str
    host: str
    ca_sha256: str
    config_key_sha256: str
    openssl_sha256: str
    system_identifier: str
    expires_at: int
    receipt: bytes


def _validate(anchor, receipt, environment, now):
    _keys(anchor, ANCHOR_KEYS); _keys(receipt, RECEIPT_KEYS)
    if type(anchor['version']) is not int or anchor['version'] != 1 or type(receipt['version']) is not int or receipt['version'] != 1:
        raise ValueError('target attestation unavailable')
    if receipt['purpose'] != 'lajur-disposable-pilot-target-v1':
        raise ValueError('target attestation unavailable')
    for field in ('project','environment','service','volume_name','volume_id'):
        if type(anchor[field]) is not str or not ID.fullmatch(anchor[field]) or receipt[field] != anchor[field]:
            raise ValueError('target attestation unavailable')
    for field in ('image_sha256','ca_sha256','signer_sha256','config_key_sha256','openssl_sha256'):
        if type(anchor[field]) is not str or not HEX.fullmatch(anchor[field]):
            raise ValueError('target attestation unavailable')
    if receipt['image_sha256'] != anchor['image_sha256'] or type(anchor['target_host']) is not str or not HOST.fullmatch(anchor['target_host']):
        raise ValueError('target attestation unavailable')
    if (receipt['mount'] != '/var/lib/postgresql' or type(receipt['public_domains']) is not int or receipt['public_domains'] != 0
        or type(receipt['tcp_proxies']) is not int or receipt['tcp_proxies'] != 0):
        raise ValueError('target attestation unavailable')
    if type(receipt['deployment']) is not str or not ID.fullmatch(receipt['deployment']):
        raise ValueError('target attestation unavailable')
    expected = {'RAILWAY_PROJECT_ID':anchor['project'], 'RAILWAY_ENVIRONMENT_ID':anchor['environment'],
                'RAILWAY_SERVICE_ID':anchor['service'], 'RAILWAY_VOLUME_NAME':anchor['volume_name'],
                'RAILWAY_DEPLOYMENT_ID':receipt['deployment']}
    if any(environment.get(key) != value for key, value in expected.items()):
        raise ValueError('target attestation unavailable')
    system_id = receipt['system_identifier']
    if type(system_id) is not str or not re.fullmatch(r'[1-9][0-9]{0,19}',system_id):
        raise ValueError('target attestation unavailable')
    issued, expires = receipt['issued_at'], receipt['expires_at']
    if type(now) is not int or type(issued) is not int or type(expires) is not int or not issued <= now < expires or not 0 < expires-issued <= 300:
        raise ValueError('target attestation unavailable')


def load(environment, *, now=None):
    """Read anchor, receipt, issuer public key and detached signature.

    All files must be root owned and not group/world writable. The digest in
    anchor is the *built* image digest obtained from an independent platform
    observation after build, so the image need not contain its own digest.
    """
    try:
        anchor = _json(_read(ROOT,'release.json',0,8192))
        raw = _read(ROOT,'receipt.json',0,8192)
        sig = _read(ROOT,'receipt.sig',0,8192)
        public = _read(ROOT,'signer.pem',0,16384)
        _keys(anchor, ANCHOR_KEYS)
        _verify_signature('/usr/bin/openssl',anchor['openssl_sha256'],public,anchor['signer_sha256'],raw,sig)
        receipt = _json(raw)
        _validate(anchor,receipt,environment,int(time.time()) if now is None else now)
        return VerifiedTarget(anchor['project'],anchor['environment'],anchor['service'],receipt['deployment'],
                              anchor['volume_name'],anchor['volume_id'],anchor['image_sha256'],
                              anchor['target_host'],anchor['ca_sha256'],anchor['config_key_sha256'],anchor['openssl_sha256'],
                              receipt['system_identifier'],receipt['expires_at'],raw)
    except Exception:
        raise ValueError('target attestation unavailable') from None


def _check_session(connection, verified):
    """Verify cluster identity on the locked, read-only local admin session."""
    import psycopg
    from psycopg.pq import TransactionStatus
    if (not isinstance(verified,VerifiedTarget) or not isinstance(connection,psycopg.Connection)
        or int(time.time()) >= verified.expires_at):
        raise ValueError('target attestation unavailable')
    if (connection.info.host != '/var/run/postgresql' or connection.info.port != 5432
        or connection.info.transaction_status != TransactionStatus.INTRANS):
        raise ValueError('target attestation unavailable')
    row = connection.execute("""SELECT current_database(), session_user, current_user,
        inet_server_addr() IS NULL,current_setting('server_version_num'),current_setting('listen_addresses'),
        current_setting('data_directory'),(SELECT system_identifier::text FROM pg_catalog.pg_control_system()),
        current_setting('transaction_read_only'),
        (SELECT count(*) FROM pg_catalog.pg_database WHERE datname NOT IN ('postgres','template0','template1')),
        (SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\\_%' ESCAPE '\\'),
        (SELECT count(*) FROM pg_catalog.pg_namespace WHERE nspname NOT IN ('public','information_schema') AND nspname NOT LIKE 'pg\\_%' ESCAPE '\\'),
        (SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')),
        (SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public')""").fetchone()
    if tuple(row or ()) != ('postgres','postgres','postgres',True,'180007','',
                            '/var/lib/postgresql/18/docker',verified.system_identifier,'on',0,0,0,0,0):
        raise ValueError('target attestation unavailable')
    if int(time.time()) >= verified.expires_at:
        raise ValueError('target attestation unavailable')
    return True


def observe(connection, environment):
    """Reverify both signed inputs and cluster; this is not write permission."""
    verified = load(environment)
    _check_session(connection, verified)
    return verified
