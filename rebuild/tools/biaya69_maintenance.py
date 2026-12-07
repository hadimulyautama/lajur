"""Sealed expense57/58 operator; source only until exact fixture promotion.

The immutable core keeps its original bytes and namespace. A reviewed local
dependency changes ONLY backup_restore's two three-sequence constants to four.
No sequence is hidden, reset, or projected out. All snapshot/restore/quarantine,
freeze ownership, role/OID, headroom and cleanup machinery remains inherited.
"""
import ast
import hashlib
import json
import os
import pathlib
import re
import signal
import sys
import types

CODE=pathlib.Path('/var/lib/postgresql/lajur-release-biaya69/code')
SCOPE={'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476','RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b','RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6','RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql','PGDATA':'/var/lib/postgresql/18/docker'}
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
BACKUP3_SHA='0f401956fe05570c233920429c12b0f7fe0f98e75c1e5987558d7f903cbf6942'
BACKUP4_SHA='435aec67cfb00fd0d2aa87dcdfbbfb43a36dfa092cf78af16937fb7828dcdc17'
MODULES=[['0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'],['0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc']]
SQL_RENDER_SHA='45605483aa0dfedcbafdad2dc9af7c99ab71bd150496c9d28d691d8790fd6e7a'  # Independent source review; Beta still requires native golden.
METADATA_56_SHA='33e9d853cbe3f388a7245cd3f5d9b9b9f214900e4847fbdc34b0ccb428b5f19b'  # Native operator56 receipt independently reviewed.
METADATA_57_SHA='0'*64
CATALOG58='6491ca10114c8219d285350aec6d779a93db123bced902cddca8663f38543cd6'
SYSTEM_AFTER58='cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2'
NEW_TABLES=frozenset(('nomor_biaya_berulang58','jadwal_biaya_berulang58','pelaksanaan_biaya_berulang58','asal_biaya_berulang58','kesehatan_biaya_berulang58'))
SEQUENCES=frozenset(('audit_draf_id_seq','audit_rekening_id_seq','pajak_nomor_seq','peristiwa_penjualan47_ordinal_seq'))
BACKUP_ANCHORS=(("len(before['sequences']) != 3","len(before['sequences']) != 4"),('tables=expected_tables, sequences=3,','tables=expected_tables, sequences=4,'))


def digest(value):
    return type(value)is str and re.fullmatch('[0-9a-f]{64}',value)is not None and value!='0'*64


def successor_backup_source(core_bytes):
    """Pure, fail-closed two-literal extension of the reviewed frozen function."""
    if hashlib.sha256(core_bytes).hexdigest()!=CORE_SHA:
        raise ValueError('Frozen shared core differs')
    text=core_bytes.decode('utf8');tree=ast.parse(text)
    functions=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='backup_restore']
    if len(functions)!=1:raise ValueError('Unique backup function required')
    node=functions[0]
    source='\n'.join(text.splitlines()[node.lineno-1:node.end_lineno])+'\n'
    if hashlib.sha256(source.encode()).hexdigest()!=BACKUP3_SHA:
        raise ValueError('Frozen backup function differs')
    for old,new in BACKUP_ANCHORS:
        if source.count(old)!=1:raise ValueError('Backup bridge anchor differs')
        source=source.replace(old,new)
    if hashlib.sha256(source.encode()).hexdigest()!=BACKUP4_SHA:
        raise ValueError('Four-sequence successor differs')
    return source


def load_core():
    path=pathlib.Path(__file__).with_name('maintenance_core.py')
    if path.is_symlink()or not path.is_file():raise ValueError('Unsafe shared core')
    data=path.read_bytes();bridge=successor_backup_source(data)
    namespace={'__name__':'lajur_frozen_core69','__file__':str(path)}
    exec(compile(data,str(path),'exec'),namespace)
    original=namespace['frozen_operation'];original_backup=namespace['backup_restore']
    # Explicit dependency injection into a COPY, never mutating core globals.
    extension=dict(namespace)
    exec(compile(bridge,'reviewed_backup4_69','exec'),extension)
    replacement=extension['backup_restore']
    bindings=dict(original.__globals__);bindings['backup_restore']=replacement
    operation=types.FunctionType(original.__code__,bindings,original.__name__,original.__defaults__,original.__closure__)
    operation.__kwdefaults__=dict(original.__kwdefaults__ or {})
    if namespace['backup_restore']is not original_backup or original.__globals__['backup_restore']is not original_backup:
        raise ValueError('Frozen namespace was changed')
    return types.SimpleNamespace(**namespace),operation


def require(ok,message):
    if not ok:raise RuntimeError(message)


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def pinned():
    return digest(SQL_RENDER_SHA)and all(digest(h)for _,h in MODULES)and digest(CATALOG58)and digest(SYSTEM_AFTER58)


def registry_contract(before,after):
    require(type(before)is list and type(after)is list,'Exact module rows required')
    require(len(before)in(53,54)and len(after)==55,'Require source56/57 and successor58')
    require(all(type(r)is list and len(r)==2 and type(r[0])is str and digest(r[1])for r in before+after),'Invalid module row')
    require([int(r[0][:4])for r in before]==list(range(4,4+len(before))),'Unexpected baseline module versions')
    require([int(r[0][:4])for r in after]==list(range(4,59))and after[-2:]==MODULES,'Unexpected successor module versions')
    require(after[:len(before)]==before,'Existing source hashes changed')
    if len(before)==54:require(before[-1]==MODULES[0],'Intermediate57 hash differs')
    return 56 if len(before)==53 else 57


def transition(before,after,expected_delta=None,*,allow_golden=False):
    require(len(before['tables'])==137 and len(after['tables'])==142,'Require137 to142 tables')
    require(set(after['tables'])-set(before['tables'])==NEW_TABLES and not set(before['tables'])-set(after['tables']),'Unexpected table transition')
    require(before['tables']['migrasi_modul']['count']in(53,54)and after['tables']['migrasi_modul']['count']==55,'Unexpected registry count')
    for name,value in before['tables'].items():
        if name!='migrasi_modul':require(after['tables'][name]==value,'Existing rows changed: '+name)
    for name in NEW_TABLES:
        require(after['tables'][name]['count']==0 and after['tables'][name]['sha256']==hashlib.sha256(b'').hexdigest(),'New table is not empty: '+name)
    require(len(before['sequences'])==4 and before['sequences']==after['sequences'],'All four sequence identities/values must be preserved')
    require(SEQUENCES==set(before['sequences']),'Unexpected baseline sequence membership')
    for key in('database_locale','data_hash_algorithm'):
        require(before[key]==after[key],'Locale/hash contract changed')
    delta={k:{'removed':[x for x in before[k]if x not in after[k]],'added':[x for x in after[k]if x not in before[k]]}for k in('definitions','acl')}
    delta=json.loads(json.dumps(delta))
    if expected_delta is None:require(allow_golden,'Reviewed metadata delta required')
    else:require(delta==json.loads(json.dumps(expected_delta)),'Unexpected metadata transition')
    return delta


def _checks(c,checks,label):
    require(type(checks)is list and checks,'Sealed readiness checks required')
    for query,expected,name in checks:
        require(type(query)is str and type(name)is str and c.execute(query).fetchone()==(expected,),label+': '+str(name))


def callback(core,config,sql_bytes):
    def install(c,before,out,deadline):
        bindings=core.system_bindings41(c);security=core.system_security41(c)
        core.record(out/'migration-intent.json',dict(operation=config['operation'],sql_sha256=config['sql_sha256'],modules=config['modules_after'][-2:],backup4_sha256=BACKUP4_SHA))
        env={'PATH':'/usr/bin:/bin','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off','LC_ALL':'C.UTF-8'}
        with(out/'migration-stdout.private').open('xb')as stream:
            os.chmod(stream.name,0o600)
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'migration57to58',deadline,data=sql_bytes,stdout=stream,env=env)
        require([list(r)for r in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]==config['modules_after'],'Successor registry differs')
        _checks(c,config['checks_after'],'Reader58 readiness')
        require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'System bindings/security changed')
        after=core.read_snapshot(c,deadline)
        delta=transition(before,after,config.get('metadata_delta'),allow_golden=config['kind']=='fixture')
        core.record(out/'metadata-transition58.json',delta);core.record(out/'snapshot-after.json',after)
        proof=dict(status='PASS_SCHEMA58',operation=config['operation'],tables_before=137,tables_after=142,sequences_retained=4,old_rows_unchanged=True,new_tables_empty=sorted(NEW_TABLES),system_bindings_unchanged=True,reader58_ready=True,rollback_min_reader='0058_biaya_berulang')
        core.record(out/'migration-verified.json',proof)
        return proof
    return install


def validate_config(config,sql_bytes):
    require(pinned(),'Reviewed renderer pins required')
    require(type(config)is dict and config.get('kind')in('fixture','beta'),'Explicit fixture/Beta kind required')
    require(re.fullmatch('[0-9a-f]{32}',config.get('operation',''))is not None,'Exact operation identity required')
    source=registry_contract(config['modules_before'],config['modules_after'])
    require(config.get('module_after')==MODULES[-1]and config.get('core_sha256')==CORE_SHA and config.get('backup4_sha256')==BACKUP4_SHA,'Frozen adapter/module identity differs')
    require(config.get('sql_sha256')==SQL_RENDER_SHA and hashlib.sha256(sql_bytes).hexdigest()==SQL_RENDER_SHA,'Official rendered SQL differs')
    require(config.get('budget_seconds')==90 and config.get('rollback_min_reader')=='0058_biaya_berulang','Unreviewed time budget/rollback reader')
    require(config.get('sequence_names_before')is not None and len(config['sequence_names_before'])==4 and SEQUENCES==set(config['sequence_names_before']),'Exact four baseline sequence names required')
    if config['kind']=='fixture':
        require(os.environ.get('LAJUR_BIAYA69_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Isolated synthetic operator only')
        attestation=config.get('fixture_attestation',{})
        require(attestation.get('status')=='ATTESTED_OWNED_SYNTHETIC_CONTAINER'and attestation.get('owner')=='root'and attestation.get('network_mode')=='none'and re.fullmatch('[0-9a-f]{64}',attestation.get('container_id',''))is not None and attestation.get('image_id')=='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8','Root-attested isolated fixture identity required')
    else:
        require(config.get('status')=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta bundle not sealed')
        target=config['target']
        require(set(target)==set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta service/deployment differs')
        require(config.get('reader58_workers0_drained')is True and config.get('operator58_rehearsal_pass')is True,'Reader/drain/rehearsal evidence missing')
        expected=METADATA_56_SHA if source==56 else METADATA_57_SHA
        require(digest(expected)and config.get('metadata_delta')is not None and canonical_sha(config['metadata_delta'])==expected,'Reviewed source-specific metadata golden required')
    return source


def run(config,sql_bytes):
    source=validate_config(config,sql_bytes)
    require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted PostgreSQL identity required')
    core,operation=load_core()
    def preflight(c):
        core.physical(c)
        require(core.system_bindings41(c)==config['system_bindings_before'],'System bindings differ')
        core.system_security41(c)
        require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction requires review')
        names=[r[0]for r in c.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename")]
        require(names==sorted(config['sequence_names_before']),'Unexpected source sequence membership')
        _checks(c,config['checks_before'],'Source'+str(source)+' readiness')
    return operation(CODE.parent/'runs'/config['operation'],config['operation'],config['modules_before'],callback(core,config,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+config['operation'][:16],preflight=preflight,expected_tables=137)


def private_file(name,expected):
    require(digest(expected)and pathlib.Path(name).name==name,'Invalid sealed source identity')
    path=CODE/name
    require(path.is_file()and not path.is_symlink()and path.stat().st_uid==os.getuid()and not path.stat().st_mode&0o077,'Unsafe sealed file')
    data=path.read_bytes();require(hashlib.sha256(data).hexdigest()==expected,'Sealed source differs')
    return data


def main():
    for path in(CODE.parent,CODE):
        require(path.is_dir()and not path.is_symlink()and path.stat().st_uid==os.getuid()and not path.stat().st_mode&0o077,'Private operator namespace differs')
    require(len(sys.argv)==3 and pathlib.Path(sys.argv[1])==CODE/'config.json','Expected sealed configuration')
    config=json.loads(private_file('config.json',sys.argv[2]))
    private_file('maintenance_core.py',CORE_SHA)
    private_file('biaya69_maintenance.py',config['main_sha256'])
    sql_bytes=private_file('migration0057_0058.sql',config['sql_sha256'])
    def interrupted(signum,frame):raise RuntimeError('Expense operator interrupted')
    for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
    result=run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))


if __name__=='__main__':main()
