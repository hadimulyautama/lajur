"""Read-only exact70-before / candidate71-after catalogue calibration.
Never changes an expected predecessor value to make a failed baseline pass.
No operational rows, credential output, role grants, pin edits or activation.
"""
from pathlib import Path
import sys,json,hashlib,re,subprocess
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools')]
from app import advances_startup70 as prior
from purchasing71_source import assembled,NAMES
from biaya69_bundle import bind
from migrasi_indeks_buku_besar import BASE_CATALOG
DOCKER=['/usr/local/bin/docker','--context','desktop-linux']
CONTAINER='186805c9d82a'
def run(db,queries):
    sql="SET statement_timeout='6000ms';\n"+'\n'.join("SELECT jsonb_build_object('key','"+key+"','value',("+bind(q,p).strip().removesuffix(';')+"));"for key,q,p in queries)
    r=subprocess.run(DOCKER+['exec','-i','-u','postgres',CONTAINER,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db],input=sql,text=True,capture_output=True,timeout=45)
    if r.returncode:raise RuntimeError(r.stderr[-3000:])
    result=[json.loads(line)for line in r.stdout.splitlines()if line.strip()];assert len(result)==len(queries)
    return {v['key']:v['value']for v in result}
def main():
    manifest=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/NATIVE-FIXTURE-SETUP.json').read_text());raw,module,_,_=assembled()
    assert manifest['status']=='PASS_SYNTHETIC_SETUP_ONLY'and manifest['module']==module and manifest['container']==CONTAINER and manifest['network']=='none'and prior.pinned()
    checks=list(prior.catalogue_checks());queries=[(hashlib.sha256(q.encode()).hexdigest(),q,p)for q,p,e in checks]
    assert len(set(k for k,_,_ in queries))==len(queries)
    new_tables=('nomor_uang_pemasok71','dokumen_uang_pemasok71','versi_uang_pemasok71','leg_uang_pemasok71','alokasi_bayar_pemasok71')
    new_functions=set(re.findall(r'CREATE(?:\s+OR\s+REPLACE)?\s+FUNCTION\s+lajur\.([a-zA-Z0-9_]+)',raw,re.I))
    new_functions.update(re.findall(r'RENAME\s+TO\s+([a-zA-Z0-9_]+)',raw,re.I))
    tables=tuple(sorted(set(prior.TABLES)|set(new_tables)));functions=tuple(sorted(set(prior.FUNCTIONS)|new_functions))
    catalog,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in tables)+")",prior.CATALOG,count=1);assert n==1
    catalog,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in functions)+")",catalog,count=1);assert n==1
    before=run('postgres',queries)
    rows=[dict(query_sha256=k,expected_before=e,observed_before=before[k],baseline_pass=before[k]==e)for(k,q,p),(_,_,e)in zip(queries,checks)]
    result={'status':'FAIL_PREDECESSOR_CATALOGUE'if any(not r['baseline_pass']for r in rows)else'BASELINE_PASS','module':module,'database':manifest['database'],'checks':rows,'private_source_tables':list(new_tables),'functions':list(functions),'financial_writes':False}
    out=ROOT/('docs/qa/paket-pemasok-lot71/CATALOGUE-CALIBRATION-'+module[1][:12]+'.json')
    if result['status']!='BASELINE_PASS':out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'status':result['status'],'mismatches':[r['query_sha256']for r in rows if not r['baseline_pass']]}));return 1
    extra=[('new_catalogue',catalog,None),('core',BASE_CATALOG,None)]
    after=run(manifest['database'],queries+extra)
    for row in rows:row.update(observed_after=after[row['query_sha256']],changed=row['observed_before']!=after[row['query_sha256']])
    assert after['core']==prior.CORE_AFTER,'Canonical core changed'
    registry=hashlib.sha256(prior.REGISTRY.encode()).hexdigest();changed={r['query_sha256']:r for r in rows if r['changed']and r['query_sha256']!=registry}
    assert all(isinstance(r['expected_before'],str)and len(r['expected_before'])==64 and isinstance(r['observed_after'],str)and len(r['observed_after'])==64 for r in changed.values()),'Unreviewed non-digest predecessor change'
    result.update(status='PASS_READ_ONLY_CATALOGUE_CALIBRATION',new_catalogue=after['new_catalogue'],catalogue_query_sha256=hashlib.sha256(catalog.encode()).hexdigest(),core=after['core'],prior_before={k:r['expected_before']for k,r in changed.items()},prior_after={k:r['observed_after']for k,r in changed.items()})
    out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'status':result['status'],'checks':len(rows),'changed_predecessor_catalogues':len(changed),'new_catalogue':result['new_catalogue'],'core_unchanged':True,'financial_writes':False}));return 0
if __name__=='__main__':sys.exit(main())
