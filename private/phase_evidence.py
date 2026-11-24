"""Verify separate signed QA preinstall and postinstall evidence.

A signed statement authenticates its issuer; target inspection and independent
recovery checks remain mandatory. Public entrypoints use release-owned pins;
no environment value can choose a trusted signing key or executable.
"""
import base64
import hashlib
import os
import re
import time
from uuid import UUID
from deployment_evidence import _json,_keys,_read,_verify_signature

PROJECT=None
ENVIRONMENT=None
SERVICE=None
VOLUME=None
VOLUME_ID=None
DATABASE='lajur_pilot_qa'
SOURCE='2dc89b4e73b3475a3b71fb84d1ecb9c916b7e4ccac98e1e2385d7e27e151ea05'
GRAPH='42fd860d0ef6852e2d53f295c59fb455fb1e8296232bcc99e730cfeef19bb8d8'
HEX=re.compile(r'[0-9a-f]{64}\Z')

PRIVATE_FILES=('dedicated_tls_materializer.py','test_dedicated_tls_materializer.py','fixture_tls_materializer.py','dedicated-tls-entry.sh','dedicated_anchor_materializer.py','test_dedicated_anchor_materializer.py','dedicated_public_hold.py','test_dedicated_public_hold.py','dedicated_private_startup.py','test_dedicated_private_startup.py','dedicated_private_preflight.py','test_dedicated_private_preflight.py','fixture_dedicated_tls.py','dedicated_role_provision.py','test_dedicated_role_provision.py','dedicated_role_readiness.py','test_dedicated_role_readiness.py','dedicated_socket_startup.py','test_dedicated_socket_startup.py','test_dedicated_smoke_contract.py','db-dedicated-smoke.sh','fixture_dedicated_prepare.py','fixture_dedicated_worker.py','dedicated-entry.sh','dedicated_release_attestation.py','test_dedicated_release_attestation.py','dedicated_install_context.py','test_dedicated_install_context.py','dedicated_disposable_entrypoint.py','test_dedicated_disposable_entrypoint.py','fixture_disposable_phase.py','disposable_installer.py','test_disposable_installer.py','fixture_gunicorn_smoke.py','fixture_disposable_install.py','fixture_http_prepare.py','fixture_http_worker.py','fixture_http_sign.py','test_hosted_draft_contract.py','disposable_allocate.py','test_disposable_allocate.py','disposable_binding.py','test_disposable_binding.py','disposable_target.py','test_disposable_target.py','test_beta_bootstrap.py','test_install_draft_authority.py','install_draft_authority.py','product-draft-rls.sql','product-draft-audit.sql','product-draft-fence.sql','test_allocate_restore.py','allocate_qa.py','test_allocate_pg.py','test_allocate_qa.py','bootstrap_first.py','entrypoint.sh','inspect_broker.py','inspect_child.py',
 'install_draft_migrations.py','migration-graph.json','phase_evidence.py','private_preflight.py',
 'seed_demo_identity.py','socket_target_preflight.py','test_bootstrap_first.py','test_inspect_broker.py',
 'test_install_draft_migrations.py','test_phase_evidence.py','test_private_preflight.py',
 'test_seed_demo_identity.py','tls-preflight.sh')


def _private_names():
    with os.scandir('/opt/lajur-private') as entries:
        found=set()
        for item in entries:
            if not item.is_file(follow_symlinks=False):raise ValueError('QA installer unavailable')
            found.add(item.name)
        return found


def _runtime_manifest():
    # The signature binds exact installer and entrypoint bytes, not merely the
    # older source snapshot. No trust pin is derived from this file.
    if _private_names()!=set(PRIVATE_FILES)|{'private-SHA256SUMS','db-build-smoke.sh'}:
        raise ValueError('QA installer unavailable')
    data=_read('/opt/lajur-private','private-SHA256SUMS',0,65536)
    rows={}
    try:
        for line in data.decode('ascii').splitlines():
            h,name=line.split('  ',1)
            if not HEX.fullmatch(h) or name in rows:raise ValueError
            rows[name]=h
        expected={'db-bootstrap.sh','db-build-smoke.sh','db-entrypoint.sh'}|{'private/'+n for n in PRIVATE_FILES}
        if set(rows)!=expected:raise ValueError
        paths={'db-bootstrap.sh':('/usr/local/bin','lajur-socket-bootstrap'),
               'db-build-smoke.sh':('/opt/lajur-private','db-build-smoke.sh'),
               'db-entrypoint.sh':('/usr/local/bin','lajur-db-entry')}
        paths.update({'private/'+n:('/opt/lajur-private',n) for n in PRIVATE_FILES})
        for name,(root,file) in paths.items():
            if _digest(_read(root,file,0))!=rows[name]:raise ValueError
    except (UnicodeError,ValueError,KeyError):raise ValueError('QA installer unavailable') from None
    return _digest(data)


def _digest(raw):return hashlib.sha256(raw).hexdigest()
def _uuid(value):
    try:return type(value) is str and str(UUID(value))==value
    except (ValueError,TypeError,AttributeError):return False

def _receipt(data,phase,target,generation,clock,cutoff):
    backup=_json(data['backup']);restore=_json(data['restore'])
    _keys(backup,('version','status','scope','target_id','generation','archive_sha256','completed_at'))
    _keys(restore,('version','status','scope','source_target_id','source_generation','restore_target_id','archive_sha256','completed_at','checks'))
    scope='lajur-draft-qa-'+phase
    if (type(backup['version']) is not int or backup['version']!=1 or type(restore['version']) is not int or restore['version']!=1
        or backup['status']!='complete' or restore['status']!='passed' or backup['scope']!=scope or restore['scope']!=scope
        or backup['target_id']!=target or type(backup['generation']) is not int or backup['generation']!=generation
        or restore['source_target_id']!=target or type(restore['source_generation']) is not int or restore['source_generation']!=generation
        or not _uuid(restore['restore_target_id']) or restore['restore_target_id']==target
        or type(backup['archive_sha256']) is not str or not HEX.fullmatch(backup['archive_sha256'])
        or restore['archive_sha256']!=backup['archive_sha256']
        or type(backup['completed_at']) is not int or type(restore['completed_at']) is not int
        or not (clock-30*86400<=backup['completed_at']<=restore['completed_at']<=cutoff<=clock)):
        raise ValueError('QA evidence unavailable')
    checks=('catalog','isolation','no_authority_keys','empty_target') if phase=='preinstall' else ('catalog','isolation','audit','drafts','no_authority_keys')
    _keys(restore['checks'],checks)
    if any(restore['checks'][key] is not True for key in checks):raise ValueError('QA evidence unavailable')
    return backup,restore


def _verify(raw,registry,phase,*,binary,binary_pin,signer_pin,clock,pre_sha=None,pre_issued=None,artifact_sha=None):
    """Private verifier for immutable production pins or explicit test pins."""
    if not all(type(x) is str and x for x in (PROJECT,ENVIRONMENT,SERVICE,VOLUME,VOLUME_ID)):raise ValueError('QA evidence unavailable')
    if phase not in ('preinstall','postinstall'):raise ValueError('QA evidence unavailable')
    names={'approval','signature','signer','backup','restore'}
    if phase=='postinstall':names.add('migration')
    if type(raw) is not dict or set(raw)!=names or any(type(raw[n]) is not bytes or not raw[n] or len(raw[n])>131072 for n in names):
        raise ValueError('QA evidence unavailable')
    if not all(type(p) is str and HEX.fullmatch(p) for p in (binary_pin,signer_pin)):
        raise ValueError('QA evidence unavailable')
    _verify_signature(binary,binary_pin,raw['signer'],signer_pin,raw['approval'],raw['signature'])
    p=_json(raw['approval'])
    keys=['version','purpose','target_id','generation','project','environment','service','volume','volume_id','database','source_sha256','graph_sha256','installer_sha256','config_sha256','backup_sha256','restore_sha256','issued_at','expires_at']
    if phase=='postinstall':keys.extend(('preinstall_sha256','migration_sha256'))
    _keys(p,keys)
    if (type(p['version']) is not int or p['version']!=2 or p['purpose']!='lajur-draft-qa-'+phase
        or not _uuid(p['target_id']) or p['target_id']!=registry.target_id
        or type(p['generation']) is not int or p['generation']!=registry.generation
        or (p['project'],p['environment'],p['service'],p['volume'],p['volume_id'],p['database'])!=(PROJECT,ENVIRONMENT,SERVICE,VOLUME,VOLUME_ID,DATABASE)
        or registry.target.database!=DATABASE or p['source_sha256']!=SOURCE or p['graph_sha256']!=GRAPH
        or type(artifact_sha) is not str or not HEX.fullmatch(artifact_sha) or p['installer_sha256']!=artifact_sha
        or p['config_sha256']!=registry.config_sha256
        or type(p['issued_at']) is not int or type(p['expires_at']) is not int or type(clock) is not int
        or not (p['issued_at']<=clock<p['expires_at'] and 0<p['expires_at']-p['issued_at']<=7*86400)
        or p['backup_sha256']!=_digest(raw['backup']) or p['restore_sha256']!=_digest(raw['restore'])):
        raise ValueError('QA evidence unavailable')
    backup,_=_receipt(raw,phase,p['target_id'],p['generation'],clock,p['issued_at'])
    if phase=='postinstall':
        if type(pre_sha) is not str or not HEX.fullmatch(pre_sha) or p['preinstall_sha256']!=pre_sha or p['migration_sha256']!=_digest(raw['migration']):raise ValueError('QA evidence unavailable')
        m=_json(raw['migration']);_keys(m,('version','status','target_id','generation','graph_sha256','preinstall_sha256','completed_at'))
        if (type(m['version']) is not int or m['version']!=1 or m['status']!='complete' or m['target_id']!=p['target_id']
            or type(m['generation']) is not int or m['generation']!=p['generation'] or m['graph_sha256']!=GRAPH
            or m['preinstall_sha256']!=pre_sha or type(m['completed_at']) is not int or type(pre_issued) is not int
            or not (pre_issued<=m['completed_at']<=backup['completed_at'])):
            raise ValueError('QA evidence unavailable')
    return _digest(raw['approval'])


def _input(values,phase):
    names={'approval','signature','signer','backup','restore'}
    if phase=='postinstall':names.add('migration')
    result={}
    for name in names:
        value=values.get('LAJUR_QA_'+phase.upper()+'_'+name.upper()+'_B64')
        if type(value) is not str or not value or len(value)>180000:raise ValueError('QA evidence unavailable')
        try:data=base64.b64decode(value.encode('ascii'),validate=True)
        except Exception:raise ValueError('QA evidence unavailable') from None
        if not data or len(data)>131072:raise ValueError('QA evidence unavailable')
        result[name]=data
    return result


def verify_preinstall(registry,values):
    from deployment_trust_anchor import RECOVERY_KEY_SHA256,OPENSSL_SHA256
    if _digest(_read('/app','SOURCE-CANDIDATE.json',0))!=SOURCE:raise ValueError('QA source unavailable')
    return _verify(_input(values,'preinstall'),registry,'preinstall',binary='/usr/bin/openssl',binary_pin=OPENSSL_SHA256,signer_pin=RECOVERY_KEY_SHA256,clock=int(time.time()),artifact_sha=_runtime_manifest())


def verify_postinstall(registry,values):
    from deployment_trust_anchor import RECOVERY_KEY_SHA256,OPENSSL_SHA256
    pre=verify_preinstall(registry,values)
    issued=_json(_input(values,'preinstall')['approval'])['issued_at']
    return _verify(_input(values,'postinstall'),registry,'postinstall',binary='/usr/bin/openssl',binary_pin=OPENSSL_SHA256,signer_pin=RECOVERY_KEY_SHA256,clock=int(time.time()),pre_sha=pre,pre_issued=issued,artifact_sha=_runtime_manifest())
