"""Read only, exact native source from the owned disposable unbilled fixture."""
from pathlib import Path
import hashlib, json, subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
o=Q/'UNBILLED74-ENTRY-PREDECESSORS.json';assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-unbilled1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
d=['/usr/local/bin/docker','--context','desktop-linux']
meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
names=['permintaan_penjualan56','pratinjau_retur47','_jaga_mutasi_pengiriman54','_validasi_kredit_retur55']
names_sql=','.join("'"+s+"'" for s in names)
sql="""BEGIN READ ONLY;SELECT jsonb_agg(jsonb_build_object('signature',p.oid::regprocedure::text,'name',p.proname,'definition',pg_get_functiondef(p.oid),'body',p.prosrc,
 'body_sha256',encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),'owner',pg_get_userbyid(p.proowner),'language',l.lanname,'result',pg_get_function_result(p.oid),
 'semantic_attributes',(to_jsonb(p)-ARRAY['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc'])||jsonb_build_object('proacl',ARRAY(SELECT a::text FROM unnest(coalesce(p.proacl,acldefault('f',p.proowner)))a ORDER BY a::text)))ORDER BY p.proname)
 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang WHERE n.nspname='lajur'AND p.proname IN("""+names_sql+");ROLLBACK;"
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,capture_output=True,text=True,timeout=30)
assert x.returncode==0,x.stderr
rows=json.loads(x.stdout);assert len(rows)==len(names) and {r['name'] for r in rows}==set(names)
assert all(hashlib.sha256(r['body'].encode()).hexdigest()==r['body_sha256'] for r in rows)
r=dict(status='PASS_READ_ONLY_NATIVE_SALES_ENTRY_CAPTURE',operation=m['operation'],source_archive_sha256=m['source_archive_sha256'],functions=rows,financial_write=False,full_ci=False,beta_touched=False)
o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],functions=len(rows),sha256=hashlib.sha256(o.read_bytes()).hexdigest())))
