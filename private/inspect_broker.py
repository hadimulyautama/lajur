"""Root-only read-only broker for signed preflight; never starts a listener."""
import os
import re
import subprocess
from socket_target_preflight import inspect_local_target

_ALLOWED=frozenset({'LAJUR_CONFIG_JSON_B64','LAJUR_CONFIG_SIGNATURE_B64','LAJUR_CONFIG_SIGNER_B64',
 'LAJUR_DATABASE_CA_B64','LAJUR_APPROVAL_JSON_B64','LAJUR_APPROVAL_SIGNATURE_B64',
 'LAJUR_APPROVAL_SIGNER_B64','LAJUR_MIGRATION_RECEIPT_B64','LAJUR_BACKUP_RECEIPT_B64',
 'LAJUR_RESTORE_RECEIPT_B64','LAJUR_INGRESS_RECEIPT_B64'})
_CHILD=['/usr/local/bin/gosu','postgres','/usr/local/bin/python3','-B','/opt/lajur-private/inspect_child.py']
_BOOTSTRAP=['/usr/local/bin/gosu','postgres','/usr/local/bin/python3','-B','/opt/lajur-private/bootstrap_first.py']
_EXTRA=frozenset({'LAJUR_QA_MIGRATOR_PASSWORD','LAJUR_QA_DEMO_0_EMAIL','LAJUR_QA_DEMO_0_PASSWORD','LAJUR_QA_DEMO_1_EMAIL','LAJUR_QA_DEMO_1_PASSWORD'})
_PHASE=re.compile(r'LAJUR_QA_(?:PREINSTALL|POSTINSTALL)_(?:APPROVAL|SIGNATURE|SIGNER|BACKUP|RESTORE|MIGRATION)_B64\Z')


def run(values,action='dry-run'):
    if action not in ('dry-run','first-allocate','first-authority','first-migrate','first-seed'):raise ValueError('QA action unavailable')
    if os.geteuid()!=0 or not inspect_local_target().local_checks_passed:
        raise ValueError('QA target unavailable')
    child_env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':'/tmp','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1',
               'PYTHONPATH':'/app:/opt/lajur-private'}
    permitted_extra=(_EXTRA if action=='first-seed' else {'LAJUR_QA_MIGRATOR_PASSWORD'} if action=='first-migrate' else set())
    for key,value in values.items():
        if key in _ALLOWED or key in permitted_extra or _PHASE.fullmatch(key) or re.fullmatch(r'LAJUR_LEDGER_(?:0|[1-9][0-9]?)_PASSWORD',key):
            if type(value) is not str or '\x00' in value:raise ValueError('QA inputs unavailable')
            child_env[key]=value
    try:
        command=_CHILD if action=='dry-run' else _BOOTSTRAP+[action]
        result=subprocess.run(command,env=child_env,check=True,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=30)
    except (OSError,subprocess.SubprocessError):raise ValueError('QA preflight unavailable') from None
    expected=(b'QA_PRIVATE_PREFLIGHT_PASSED\n' if action=='dry-run' else ('QA_'+action.upper().replace('-','_')+'_PASSED\n').encode())
    if result.stdout!=expected:raise ValueError('QA preflight unavailable')
    return True

if __name__=='__main__':
    import sys
    try:
        if len(sys.argv)!=2:raise ValueError
        run(dict(os.environ),sys.argv[1]);print('QA action passed; listener unchanged')
    except Exception:raise SystemExit('QA action unavailable; listener unchanged') from None
