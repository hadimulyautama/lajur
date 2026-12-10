"""Stage/run only root-authorized official four-function synthetic fixture refresh."""
import hashlib,io,json,subprocess,sys,tarfile
from pathlib import Path
from native_client import ROOT,DOCKER
from diagnose_source70_baselines import read
sys.path[:0]=[str(ROOT/'rebuild/tools')]
import package72_maintenance as operator

TARGET='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
CODE='/var/lib/postgresql/lajur-fixture70-official-refresh-v2/code'
F=ROOT/'docs/qa/paket-pemasok-lot71'


def run(args,body=None,timeout=45):
    result=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
    if result.returncode:raise RuntimeError(result.stderr.decode()[-3500:])
    return result.stdout


def main():
    output=F/'SOURCE70-OFFICIAL-FOUR-FUNCTION-REFRESH-v2.json'
    if output.exists():raise RuntimeError('Existing refresh receipt; readback before any retry')
    readback=json.loads((F/'SOURCE70-FOUR-FUNCTION-DRYRUN-PARSER-READBACK.json').read_text())
    if readback['status']!='PASS_FAILED_DRYRUN_SOURCE_UNCHANGED'or readback['full_snapshot_equal']is not True:
        raise RuntimeError('Full source reconciliation of failed dry-run required')
    diagnosis=json.loads((F/'SOURCE70-DEFAULTS-READONLY-DIAGNOSIS.json').read_text())
    assert diagnosis['observations']['native186']['registry70']==operator.SOURCE_MODULE[1]
    assert diagnosis['observations']['native186']['metadata_sha256']==operator.SOURCE_METADATA
    if run(['inspect','--format','{{.HostConfig.NetworkMode}}',TARGET]).strip()!=b'none':raise RuntimeError('Existing isolated541 required')
    signatures=diagnosis['changed_functions']
    # Fresh native186 proof is read-only; recorded official definitions remain
    # exact rather than reconstructed from a guessed source version.
    for signature,value in diagnosis['function_definitions']['native186'].items():
        from native_client import literal
        q="SELECT md5(pg_get_functiondef(p.oid))FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname||'('||pg_get_function_identity_arguments(p.oid)||')'="+literal(signature)+";"
        if read('186805c9d82a','SELECT to_jsonb(x)FROM('+q.rstrip(';')+')q(x);')!=value['definition_md5']:raise RuntimeError('Official native186 definition changed')
    files={name:(ROOT/'rebuild/tools'/name).read_bytes()for name in operator.dependencies()}
    files['package72_maintenance.py']=Path(operator.__file__).read_bytes()
    files['update_fixture70_four_functions.py']=(ROOT/'tests/supplier_money71/update_fixture70_four_functions.py').read_bytes()
    files['official-functions.json']=json.dumps(dict(functions=diagnosis['function_definitions']['native186'],original_functions=diagnosis['function_definitions']['scratch541']),indent=2).encode()
    cfg=dict(files={name:hashlib.sha256(raw).hexdigest()for name,raw in files.items()},four_signatures=signatures)
    files['config.json']=json.dumps(cfg,indent=2).encode()
    state=dict(status='INTENT_FIXTURE70_REFRESH_STAGE',container=TARGET,code_path=CODE,config_sha256=hashlib.sha256(files['config.json']).hexdigest(),phase='BEFORE_STAGE',freeze=False,beta_changes=False)
    def save():output.write_text(json.dumps(state,indent=2)+'\n')
    save()
    try:
        run(['exec','-u','postgres',TARGET,'sh','-c','umask 077; mkdir '+CODE.rsplit('/',1)[0]+' && mkdir '+CODE])
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w')as tar:
            for name,raw in files.items():
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.uid=info.gid=999;tar.addfile(info,io.BytesIO(raw))
        run(['exec','-i','-u','postgres',TARGET,'tar','-x','--no-same-owner','-C',CODE],stream.getvalue())
        state['phase']='PRIVATE_FILES_STAGED';save()
        raw=run(['exec','-u','postgres','-e','PYTHONDONTWRITEBYTECODE=1',TARGET,'/usr/local/bin/python',CODE+'/update_fixture70_four_functions.py',state['config_sha256']],timeout=105)
        result=json.loads(run(['exec','-u','postgres',TARGET,'cat',CODE+'/result.json']))
        state.update(status=result['status'],phase=result['phase'],result=result,stdout=raw.decode());save();print(json.dumps(result),flush=True)
    except BaseException as error:
        state.update(status='STOP_RECONCILE_FIXTURE70_REFRESH',error_type=type(error).__name__,error=str(error));save();raise


if __name__=='__main__':main()
