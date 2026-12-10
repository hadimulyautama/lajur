"""Stage source privately and run ONLY the authorized transactional calibrator."""
import hashlib,io,json,re,subprocess,sys,tarfile
from pathlib import Path
from native_client import ROOT,DOCKER
sys.path[:0]=[str(ROOT/'rebuild/tools')]
import package72_bundle as bundle
import package72_maintenance as operator

TARGET='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
FINAL='5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1'
CODE='/var/lib/postgresql/lajur-package72-calibration5a6a/code'
F=ROOT/'docs/qa/paket-pemasok-lot71'


def run(args,body=None,timeout=55):
    result=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
    if result.returncode:raise RuntimeError(result.stderr.decode()[-3500:])
    return result.stdout


def main():
    receipt=F/'PACKAGE72-ROLLBACK-CALIBRATION-5a6ad0adafa0.json'
    if receipt.exists():raise RuntimeError('Read existing stage/result receipt before repeating')
    sources=bundle.sources();assert sources[-1].MIGRATION_SHA==FINAL and not operator.pinned()
    if run(['inspect','--format','{{.HostConfig.NetworkMode}}',TARGET]).strip()!=b'none':raise RuntimeError('Isolated fixture required')
    image=run(['inspect','--format','{{.Image}}',TARGET]).decode().strip()
    if image!='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8':raise RuntimeError('Existing frozen fixture image differs')
    run(['exec','-u','postgres',TARGET,'/usr/local/bin/python','-c','import psycopg;print(psycopg.__version__)'])
    sql=bundle.migration()
    prefix='\\set ON_ERROR_STOP on\nBEGIN;\n';suffix='COMMIT;\n\\echo LAJUR_PACKAGE_0071_0072_COMMITTED\n'
    if not sql.startswith(prefix)or not sql.endswith(suffix):raise RuntimeError('Exact atomic renderer framing differs')
    body=sql[len(prefix):-len(suffix)]
    if re.search(r'^COMMIT\s*;',body,re.M|re.I)or re.search(r'^\\',body,re.M):raise RuntimeError('Unsafe calibration payload framing')
    files={name:(ROOT/'rebuild/tools'/name).read_bytes()for name in operator.dependencies()}
    files['package72_maintenance.py']=Path(operator.__file__).read_bytes()
    files['calibrate_package72_in_container.py']=(ROOT/'tests/supplier_money71/calibrate_package72_in_container.py').read_bytes()
    files['calibration-body.sql']=body.encode()
    before=bundle.checks(sources[-2]);after=bundle.checks(sources[-1])
    config=dict(files={name:hashlib.sha256(raw).hexdigest()for name,raw in files.items()},
        checks_before=before,checks_after=after,checks_before_sha256=operator.canonical_sha(before),
        checks_after_sha256=operator.canonical_sha(after),sql_render_sha256=hashlib.sha256(sql.encode()).hexdigest())
    files['calibration.json']=json.dumps(config,indent=2).encode()
    state=dict(status='INTENT_STAGE_PACKAGE72_ROLLBACK_CALIBRATION',container=TARGET,image=image,code_path=CODE,
        module=operator.MODULES[-1],config_sha256=hashlib.sha256(files['calibration.json']).hexdigest(),phase='INTENT_BEFORE_STAGE',
        global_role_freeze=False,beta_changes=False)
    def save():receipt.write_text(json.dumps(state,indent=2,sort_keys=True)+'\n')
    save()
    try:
        # No existing namespace may be overwritten. All files are created by
        # uid999 with0600; this does not invoke operator main/run/freeze.
        run(['exec','-u','postgres',TARGET,'sh','-c','umask 077; mkdir '+CODE.rsplit('/',1)[0]+' && mkdir '+CODE])
        archive=io.BytesIO()
        with tarfile.open(fileobj=archive,mode='w')as tar:
            for name,raw in files.items():
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.uid=info.gid=999
                tar.addfile(info,io.BytesIO(raw))
        run(['exec','-i','-u','postgres',TARGET,'tar','-x','--no-same-owner','-C',CODE],archive.getvalue())
        state['phase']='PRIVATE_SOURCE_STAGED';save()
        output=run(['exec','-u','postgres','-e','PYTHONDONTWRITEBYTECODE=1',TARGET,'/usr/local/bin/python',CODE+'/calibrate_package72_in_container.py',state['config_sha256']],timeout=110)
        result=json.loads(run(['exec','-u','postgres',TARGET,'cat',CODE+'/result.json']))
        state.update(status=result['status'],phase=result['phase'],result=result,stdout=output.decode());save()
        print(json.dumps(dict(status=state['status'],receipt=str(receipt),pins=result['proposed_pins'],seconds=result['seconds'])),flush=True)
    except BaseException as error:
        state.update(status='STOP_RECONCILE_PACKAGE72_CALIBRATION',error_type=type(error).__name__,error=str(error));save();raise


if __name__=='__main__':main()
