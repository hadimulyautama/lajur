"""Rollback rehearsal of the private source/writer bridge; no release gate claim."""
from pathlib import Path
import json,subprocess,hashlib,argparse,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
a=argparse.ArgumentParser();a.add_argument('--attempt',required=True);args=a.parse_args();assert re.fullmatch('[1-9][0-9]{0,2}',args.attempt)
out=Q/f'RETURN74-BRIDGE-REHEARSAL-v{args.attempt}.json';assert not out.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-source1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0]
assert meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
paths=[W/'backend/migrations'/n for n in ['0074_tax_components.sql','0074_purchase_return_sources.sql','0074_purchase_return_stock.sql','0074_purchase_return_bridge.sql']]
r=dict(status='INTENT_ROLLED_BACK_BRIDGE_REHEARSAL',pins={str(x.relative_to(W)):hashlib.sha256(x.read_bytes()).hexdigest()for x in paths},full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def run(sql):return subprocess.run(d+['exec','-i','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=30)
snapshot="""SELECT jsonb_build_object('tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'source_table_absent',to_regclass('lajur.asal_baris_retur74')IS NULL,'writers',(SELECT jsonb_object_agg(p.oid::regprocedure::text,md5(prosrc))FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND(p.proname LIKE'%penyelesaian%'OR p.proname='_snapshot_balik_pembelian26')),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x));"""
save();b=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert b.returncode==0,b.stderr;r['before']=json.loads(b.stdout);save()
tests="""
SET LOCAL ROLE postgres;
DO $test74$
DECLARE h lajur.pembelian_barang_stok%ROWTYPE;s jsonb;p jsonb;r jsonb;positive integer:=0;negative integer:=0;src jsonb;
BEGIN
 FOR h IN SELECT x.* FROM lajur.pembelian_barang_stok x WHERE x.jenis='masuk'
 AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(x.perusahaan_id,x.id))
 AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok later WHERE(later.perusahaan_id,later.akar_id)=(x.perusahaan_id,x.akar_id)AND later.jenis='masuk'AND later.versi>x.versi)LOOP
  src:=jsonb_build_object('kind','direct_invoice','document_id',h.akar_id,'version_id',h.id,'revision',h.versi);
  p:=jsonb_build_object('company_id',h.perusahaan_id,'document_id',gen_random_uuid(),'request_id',gen_random_uuid(),'event_id',gen_random_uuid(),
   'revision',0,'kind','return','action','create','source',src,'reason','',
   'input',jsonb_build_object('kind','return','returned_on',h.tanggal,'vendor_credit_account','1200','reference','Fixture',
    'items',jsonb_build_array(jsonb_build_object('order_item_id',lajur._id_baris_retur74(h.perusahaan_id,h.id,1::smallint),'quantity','1'))));
  r:=lajur._perintah_penyelesaian69(p);IF r IS DISTINCT FROM p THEN RAISE EXCEPTION 'Parser changed command';END IF;
  s:=lajur._sumber_penyelesaian69(h.perusahaan_id,p);
  IF s IS DISTINCT FROM lajur._sumber_retur_stok74(h.perusahaan_id,src)THEN RAISE EXCEPTION 'Resolver adapter mismatch';END IF;
  r:=lajur._baca_sumber_penyelesaian69(h.perusahaan_id,'return',h.akar_id);
  IF r->>'kind'<>'direct_invoice'OR(r->>'version_id')::uuid<>h.id OR(r->>'document_id')::uuid<>h.akar_id
   OR(r->>'available_minor')::bigint<>h.total OR(r->>'recognized_on')::date<>h.tanggal
   OR(r->'warehouse'->>'value')::uuid<>h.gudang_id OR jsonb_array_length(r->'items')<>jsonb_array_length(s->'items')THEN RAISE EXCEPTION 'Reader source mismatch';END IF;
  BEGIN PERFORM lajur._perintah_penyelesaian69(p||jsonb_build_object('event_id',h.id));RAISE EXCEPTION 'Event collides with source';EXCEPTION WHEN SQLSTATE '22023'THEN negative:=negative+1;END;
  BEGIN PERFORM lajur._perintah_penyelesaian69(p||jsonb_build_object('kind','invoice'));RAISE EXCEPTION 'Direct used as invoice source';EXCEPTION WHEN SQLSTATE '22023'THEN negative:=negative+1;END;
  IF h.akar_id=h.id THEN
   BEGIN PERFORM lajur._perintah_penyelesaian69(jsonb_set(p,'{source,revision}','2'));RAISE EXCEPTION 'Root-version collision for revision2';EXCEPTION WHEN SQLSTATE '22023'THEN negative:=negative+1;END;
  END IF;
  positive:=positive+1;
 END LOOP;
 IF positive=0 THEN RAISE EXCEPTION 'Missing direct source coverage';END IF;
 RAISE NOTICE 'Direct source/parser/reader %, negative %',positive,negative;
END $test74$;
SELECT jsonb_build_object('status','PASS_SOURCE_PARSER_READER_COMPILE_ROLLBACK_ONLY','financial_posting_tested',false,'app_rbac_tested',false,'writer_functions',11);
"""
p=run('BEGIN;\n'+''.join(x.read_text()+'\n'for x in paths)+tests+'ROLLBACK;')
(Q/f'RETURN74-BRIDGE-REHEARSAL-v{args.attempt}.stdout.log').write_text(p.stdout);(Q/f'RETURN74-BRIDGE-REHEARSAL-v{args.attempt}.stderr.log').write_text(p.stderr)
r.update(exit=p.returncode,stderr_sha256=hashlib.sha256(p.stderr.encode()).hexdigest());save()
a=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert a.returncode==0,a.stderr;r['after']=json.loads(a.stdout);r['rollback_unchanged']=r['before']==r['after'];save();assert r['rollback_unchanged']
if p.returncode:r['status']='FAIL_BRIDGE_REHEARSAL_ROLLED_BACK';save();print(p.stderr[:2600]);raise SystemExit(p.returncode)
r.update(status='PASS_ROLLED_BACK_BRIDGE_SOURCE_REHEARSAL',result=json.loads(p.stdout));save();print(json.dumps({k:v for k,v in r.items()if k not in ['before','after']}))
