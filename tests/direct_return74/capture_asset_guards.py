"""Read-only definition/attribute capture from the already-owned synthetic73 clone.
Not a deployment pin or permission change. Guard source reviewed before compose.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_PREVIEW_WRITER_HELD';o=Q/'ASSET74-GUARDS-PREDECESSOR.json';assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
sql="""BEGIN READ ONLY;
SELECT jsonb_build_object('functions',(SELECT jsonb_agg(jsonb_build_object('signature',p.oid::regprocedure::text,'source',p.prosrc,'body',pg_get_functiondef(p.oid),'attributes',to_jsonb(p)-'prosrc','owner',pg_get_userbyid(p.proowner),'language',l.lanname,'result',pg_get_function_result(p.oid))ORDER BY p.proname)
 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang WHERE n.nspname='lajur'
 AND p.proname IN('simpan_rencana_susut_kandidat','posting_susut_fixture','jalankan_susut_aset62','balik_susut_fixture','simpan_nonstok_kandidat')),
 'views',(SELECT jsonb_object_agg(c.relname,jsonb_build_object('definition',pg_get_viewdef(c.oid,true),'options',c.reloptions,'owner',pg_get_userbyid(c.relowner),'acl',c.relacl))FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN('dokumen_fisik_stok','peristiwa_stok')));
ROLLBACK;"""
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=30);assert x.returncode==0,x.stderr;v=json.loads(x.stdout);assert len(v['functions'])==5 and len(v['views'])==2;o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(dict(status='PASS_READONLY_ASSET_GUARD_CAPTURE',sha256=hashlib.sha256(o.read_bytes()).hexdigest(),functions=[f['signature']for f in v['functions']],views=list(v['views']))))
