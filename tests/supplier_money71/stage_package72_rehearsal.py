"""Plan/stage the sealed fixture operator. There is deliberately NO run action.

Plan probes existing scope/capacity read-only. Stage creates only a fresh
private source/config namespace. Frozen operation/global role freeze must be
launched separately by root after browser/QA clients have been coordinated.
"""
import argparse,hashlib,io,json,os,subprocess,sys,tarfile
from pathlib import Path
from uuid import uuid4
from native_client import ROOT,DOCKER
sys.path[:0]=[str(ROOT/'rebuild/tools')]
import package72_bundle as bundle
import package72_maintenance as operator

TARGET='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
IMAGE='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8'
F=ROOT/'docs/qa/paket-pemasok-lot71'


def run(args,body=None):
    result=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=30)
    if result.returncode:raise RuntimeError(result.stderr.decode()[-2500:])
    return result.stdout


def probe():
    info=json.loads(run(['inspect','--format','{{json .}}',TARGET]))
    if info['Id']!=TARGET or info['Image']!=IMAGE or info['HostConfig']['NetworkMode']!='none':
        raise RuntimeError('Exact existing owned fixture/image/network required')
    script="""import os,json
from pathlib import Path
base=Path('/var/lib/postgresql/lajur-maintenance');marker=base/'scope.json'
def attrs(p):
 s=p.stat();return dict(uid=s.st_uid,gid=s.st_gid,mode=s.st_mode&0o777,nlink=s.st_nlink,symlink=p.is_symlink())
fs=os.statvfs('/var/lib/postgresql')
print(json.dumps(dict(mount=os.path.ismount('/var/lib/postgresql'),namespace=attrs(base),marker=attrs(marker),scope=json.loads(marker.read_text()),free_bytes=fs.f_bavail*fs.f_frsize,new_namespace_exists=Path('/var/lib/postgresql/lajur-release-package72').exists())))
"""
    value=json.loads(run(['exec','-u','postgres',TARGET,'/usr/local/bin/python','-c',script]))
    if not value['mount']or value['namespace']!={'uid':999,'gid':999,'mode':0o700,'nlink':value['namespace']['nlink'],'symlink':False}:
        raise RuntimeError('Frozen private maintenance namespace differs')
    if value['marker']!={'uid':999,'gid':999,'mode':0o600,'nlink':1,'symlink':False}:
        raise RuntimeError('Frozen private scope marker differs')
    scope=value['scope'];target=scope.get('target',{})
    if scope.get('purpose')!='LAJUR_INTERNAL_MAINTENANCE'or scope.get('version')!=1 or target.get('kind')!='fixture'or target.get('owner')!='root'or target.get('container_id')!=TARGET:
        raise RuntimeError('Existing namespace belongs to another scope; never overwrite')
    sql="BEGIN READ ONLY;SELECT jsonb_build_object('module',lajur.registri_uang_muka70(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul),'database_bytes',pg_database_size(current_database()),'version',current_setting('server_version_num'),'data_directory',current_setting('data_directory'),'database',current_database());ROLLBACK;"
    db=json.loads(run(['exec','-i','-u','postgres',TARGET,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d','postgres'],sql.encode()))
    if db['module']!=operator.SOURCE_MODULE[1]or db['tables']!=200 or db['markers']!=67 or db['version']!='180007'or db['data_directory']!='/var/lib/postgresql/18/docker'or db['database']!='postgres':
        raise RuntimeError('Actual source70 physical/registry footprint differs')
    needed=max(512*1024**2,5*db['database_bytes']+256*1024**2)
    value.update(database=db,required_bytes=needed,capacity_pass=value['free_bytes']>=needed,
        memory_limit_bytes=info['HostConfig']['Memory'],image=IMAGE,container=TARGET)
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('plan','stage'))
    parser.add_argument('--source-app-sha')
    parser.add_argument('--source-db-sha')
    parser.add_argument('--operation')
    args=parser.parse_args()
    if not operator.pinned():raise RuntimeError('All five reviewed operator pins required before staging')
    sources=bundle.sources();sql=bundle.migration().encode()
    if hashlib.sha256(sql).hexdigest()!=operator.SQL_RENDER_SHA:raise RuntimeError('Sealed combined renderer differs')
    module=sources[-1].MIGRATION_SHA
    output=F/('PACKAGE72-'+('STAGE-PLAN-'if args.action=='plan'else'STAGED-')+module[:12]+'.json')
    if output.exists():raise RuntimeError('Inspect existing staging receipt; do not repeat or overwrite')
    capacity=probe()
    state=dict(status='PASS_READONLY_REHEARSAL_STAGE_PLAN'if capacity['capacity_pass']else'HOLD_REHEARSAL_CAPACITY',
        module=operator.MODULES[-1],scope_capacity=capacity,operator_pins_sealed=True,
        actual_operation_run=False,global_role_freeze=False,beta_changes=False,
        code_path=str(operator.CODE),requires_before_execution='Root coordinates browser/QA stop, flags0 and reader/drain gates. This script never launches operation.',
        source_sha_arguments_required_for_stage=['--source-app-sha','--source-db-sha'])
    if args.action=='stage':
        if not capacity['capacity_pass']or capacity['new_namespace_exists']:raise RuntimeError('Capacity/fresh namespace required; no overwrite or cleanup')
        if not operator.shared.commit(args.source_app_sha)or not operator.shared.commit(args.source_db_sha):
            raise RuntimeError('Explicit exact source app/DB commit provenance required')
        att=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id=TARGET,image_id=IMAGE)
        calibration=json.loads((F/('PACKAGE72-ROLLBACK-CALIBRATION-'+module[:12]+'-official-install.json')).read_text())
        if calibration['status']!='PASS_FULL_METADATA70_TO72_ROLLBACK_CALIBRATION':raise RuntimeError('Successful exact rollback calibration required')
        bindings=calibration['result']['system_bindings_before']
        config,sql=bundle.prepare('fixture',bindings,source_app_sha=args.source_app_sha,source_db_sha=args.source_db_sha,
            operation=args.operation or uuid4().hex,fixture_attestation=att)
        previous=os.environ.get('LAJUR_PACKAGE72_OPERATOR_FIXTURE')
        os.environ['LAJUR_PACKAGE72_OPERATOR_FIXTURE']='SYNTHETIC_CORE_ONLY'
        try:operator.validate(config,sql)
        finally:
            if previous is None:os.environ.pop('LAJUR_PACKAGE72_OPERATOR_FIXTURE',None)
            else:os.environ['LAJUR_PACKAGE72_OPERATOR_FIXTURE']=previous
        files={name:(ROOT/'rebuild/tools'/name).read_bytes()for name in operator.dependencies()}
        files['package72_maintenance.py']=Path(operator.__file__).read_bytes()
        files['migration0071_0072.sql']=sql
        files['config.json']=json.dumps(config,indent=2).encode()
        state.update(status='INTENT_STAGE_ONLY_PACKAGE72',operation=config['operation'],config_sha256=hashlib.sha256(files['config.json']).hexdigest(),
            source_file_sha256={name:hashlib.sha256(raw).hexdigest()for name,raw in files.items()})
        output.write_text(json.dumps(state,indent=2)+'\n')
        parent=str(operator.CODE.parent)
        run(['exec','-u','postgres',TARGET,'sh','-c','umask 077; mkdir '+parent+' && mkdir '+str(operator.CODE)+' '+parent+'/runs'])
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w')as archive:
            for name,raw in files.items():
                item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600;item.uid=item.gid=999;archive.addfile(item,io.BytesIO(raw))
        run(['exec','-i','-u','postgres',TARGET,'tar','-x','--no-same-owner','-C',str(operator.CODE)],stream.getvalue())
        check="""import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,'/var/lib/postgresql/lajur-release-package72/code')
import package72_maintenance as op
raw=op.private_file('config.json',sys.argv[1]);c=json.loads(raw)
for n,h in op.dependencies().items():op.private_file(n,h)
op.private_file('package72_maintenance.py',c['main_sha256'])
s=op.private_file('migration0071_0072.sql',c['sql_sha256']);op.validate(c,s)
core,_,_=op.inherited().load_engine();op.inherited().inherited()._shared_namespace(core,c)
print(json.dumps(dict(status='PASS_PRIVATE_STAGE_ONLY_NO_OPERATION',operation=c['operation'])))
"""
        checked=json.loads(run(['exec','-u','postgres','-e','LAJUR_PACKAGE72_OPERATOR_FIXTURE=SYNTHETIC_CORE_ONLY','-e','PYTHONDONTWRITEBYTECODE=1',TARGET,'/usr/local/bin/python','-c',check,state['config_sha256']]))
        state.update(status=checked['status'],stage_verification=checked)
    output.write_text(json.dumps(state,indent=2)+'\n')
    print(json.dumps(dict(status=state['status'],receipt=str(output),free_bytes=capacity['free_bytes'],required_bytes=capacity['required_bytes'],capacity_pass=capacity['capacity_pass'],actual_operation_run=False)),flush=True)


if __name__=='__main__':main()
