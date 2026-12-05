"""Render-only configuration for the shared43 operator; no network or DB writes."""
import hashlib
from pathlib import Path
from uuid import uuid4
import penawaran_maintenance as operator
from migrasi_kontak import ROOT
from migrasi_penawaran import migration
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY

def bind(query,params):
    for value in params or():
        if '%s'not in query:raise ValueError('Missing static placeholder')
        query=query.replace('%s',literal(value),1)
    if '%s'in query:raise ValueError('Unbound static placeholder')
    return query

def prepare(kind,bindings,*,operation=None,metadata_delta=None,target=None):
    import sys
    sys.path.insert(0,str(ROOT))
    from app import berulang_perusahaan_gate as prior,penawaran_gate as successor
    if kind not in('fixture','beta')or not successor.pinned():raise ValueError('Exact reviewed43 pins required')
    raw=migration().encode()
    if hashlib.sha256(raw).hexdigest()!=operator.SQL_RENDER_SHA:raise ValueError('Official43 SQL render requires renewed review')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=42)
    if len(paths)!=39:raise ValueError('Unexpected source registry')
    def checks(values,label):return [[bind(q,p),v,label+' '+str(i)]for i,(q,p,v)in enumerate(values)]
    before=checks(prior.checks(),'source42')+[[BASE_CATALOG,EXPECTED_BASE,'ledger base'],[INDEX_READY,True,'index32'],[successor.FOOTPRINT,False,'quote43 absent']]
    after=checks(successor.checks(),'reader43')+[[BASE_CATALOG,EXPECTED_BASE,'ledger base'],[INDEX_READY,True,'index32']]
    config=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,module_after=operator.MODULE,modules_before=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths],checks_before=before,checks_after=after,system_bindings_before=bindings,metadata_delta=metadata_delta,sql_sha256=hashlib.sha256(raw).hexdigest(),core_sha256=operator.CORE_SHA,main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest())
    if target is not None:config['target']=target
    return config,raw

def bootstrap(config_sha):
    """Isolated Python launcher: authenticate every source byte before execution."""
    import re
    if not re.fullmatch('[0-9a-f]{64}',config_sha):raise ValueError('Expected exact sealed configuration hash')
    return '''import hashlib,json,os,pathlib,sys
p=pathlib.Path('/var/lib/postgresql/lajur-release-quote43/code')
if (os.getuid(),os.getgid())!=(999,999)or not os.path.ismount('/var/lib/postgresql'):raise RuntimeError('Physical identity mismatch')
for directory in(p.parent,p):
 if directory.is_symlink()or not directory.is_dir()or directory.stat().st_uid!=os.getuid()or directory.stat().st_mode&0o077:raise RuntimeError('Private43 namespace differs')
def checked(name,digest):
 f=p/name
 if f.is_symlink()or not f.is_file()or f.stat().st_uid!=os.getuid()or f.stat().st_mode&0o077:raise RuntimeError('Sealed43 file differs')
 data=f.read_bytes()
 if hashlib.sha256(data).hexdigest()!=digest:raise RuntimeError('Sealed43 source hash differs')
 return data
config_sha='''+repr(config_sha)+'''
cfg=json.loads(checked('config.json',config_sha))
if cfg['core_sha256']!='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14':raise RuntimeError('Reviewed shared core differs')
checked('maintenance_core.py',cfg['core_sha256'])
checked('migration0043.sql',cfg['sql_sha256'])
main=checked('penawaran_maintenance.py',cfg['main_sha256'])
sys.argv=[str(p/'penawaran_maintenance.py'),str(p/'config.json'),config_sha]
exec(compile(main,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
'''
