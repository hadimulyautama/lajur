"""Read-only defaults186/541 schema provenance comparison, no Python on186.
Only pg_catalog, registry and saved QA receipts are read. No operational data,
restore, create, DDL, calibration, freeze or source pin edits.
"""
import ast,difflib,hashlib,json,subprocess,sys
from pathlib import Path
from native_client import ROOT,DOCKER,literal
sys.path[:0]=[str(ROOT/'rebuild/tools')]
import package72_maintenance as operator

F=ROOT/'docs/qa/paket-pemasok-lot71'
SOURCES={'native186':'186805c9d82a','scratch541':'541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'}


def read(container,query):
    sql='BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\nSET LOCAL statement_timeout=\'10s\';\n'+query+'\nROLLBACK;'
    result=subprocess.run(DOCKER+['exec','-i','-u','postgres',container,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=35)
    if result.returncode:raise RuntimeError(result.stderr[-2000:])
    return json.loads(result.stdout)


def main():
    out=F/'SOURCE70-DEFAULTS-READONLY-DIAGNOSIS.json'
    if out.exists():raise RuntimeError('Existing diagnosis receipt; inspect before repeating')
    tree=ast.parse((ROOT/'rebuild/tools/maintenance_core.py').read_text())
    queries=next(ast.literal_eval(node.value)for node in tree.body if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='QUERIES'for t in node.targets))
    query="WITH defs(kind,name,attrs)AS("+queries['definitions']+"),acls(kind,name,grantee,grantor,privilege,grantable)AS("+queries['acl']+") SELECT jsonb_build_object('definitions',(SELECT jsonb_agg(jsonb_build_array(kind,name,attrs))FROM defs),'acl',(SELECT jsonb_agg(jsonb_build_array(kind,name,grantee,grantor,privilege,grantable))FROM acls),'modules',(SELECT jsonb_agg(jsonb_build_array(versi,sha256)ORDER BY versi)FROM lajur.migrasi_modul),'registry70',lajur.registri_uang_muka70(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'database_bytes',pg_database_size(current_database()));"
    observed={}
    for name,container in SOURCES.items():
        mode=subprocess.check_output(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',container],text=True).strip()
        if mode!='none':raise RuntimeError('Only existing isolated fixtures allowed')
        value=read(container,query)
        value['metadata_sha256']=operator.shared.metadata_digest(value)
        value['container']=container;observed[name]=value
    native=observed['native186'];scratch=observed['scratch541']
    delta=operator.shared.metadata_delta(native,scratch)
    changed_functions=sorted({name for rows in delta['definitions'].values()for kind,name,_ in rows if kind=='function'})
    function_query="SELECT coalesce(jsonb_object_agg(signature,jsonb_build_object('definition',definition,'body',body,'definition_md5',md5(definition))),'{}')FROM(SELECT p.proname||'('||pg_get_function_identity_arguments(p.oid)||')' signature,pg_get_functiondef(p.oid)definition,p.prosrc body FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname||'('||pg_get_function_identity_arguments(p.oid)||')'=ANY(ARRAY["+','.join(literal(s)for s in changed_functions)+"]::text[]))x;"
    bodies={name:read(container,function_query)for name,container in SOURCES.items()}
    diffs={signature:list(difflib.unified_diff(bodies['native186'].get(signature,{}).get('definition','').splitlines(),bodies['scratch541'].get(signature,{}).get('definition','').splitlines(),fromfile='native186/exact70',tofile='scratch541/older70',lineterm=''))for signature in changed_functions}
    module_changes=[dict(version=a[0],native=a[1],scratch=b[1])for a,b in zip(native['modules'],scratch['modules'])if a!=b]
    provenance={}
    for name in ('FRESH70-LAB.json','FRESH70-WIB-LAB.json','CALIBRATION70-RECOVERY1-SEAL.json','CALIBRATION70-WIB-SEAL.json'):
        path=ROOT/'docs/qa/dp-pembelian86'/name;record=json.loads(path.read_text())
        provenance[name]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),fields={k:record[k]for k in('status','operation','container','name','module','target_metadata','source_archive_sha256','image')if k in record})
    result=dict(status='PASS_READONLY_SOURCE70_PROVENANCE_DIAGNOSIS',observations=observed,
        schema_delta_native_to_scratch=delta,changed_functions=changed_functions,function_definitions=bodies,
        function_diffs=diffs,module_changes=module_changes,receipt_provenance=provenance,
        source_expected=dict(module=operator.SOURCE_MODULE[1],metadata=operator.SOURCE_METADATA),
        writes=False,create_restore_freeze=False,beta_changes=False,
        limitation='Only metadata/registry/source definition comparison; no rehearsal or fixture mutation.')
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(status=result['status'],defaults={k:dict(registry=v['registry70'],metadata=v['metadata_sha256'],tables=v['tables'],database_bytes=v['database_bytes'])for k,v in observed.items()},changed_functions=changed_functions,delta_counts={k:{side:len(rows)for side,rows in sides.items()}for k,sides in delta.items()},module_changes=module_changes,function_diffs=diffs)),flush=True)


if __name__=='__main__':main()
