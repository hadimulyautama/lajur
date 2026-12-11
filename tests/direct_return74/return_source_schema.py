"""Schema/source-adapter tests in one rolled-back transaction, not route QA."""
from pathlib import Path
import json, subprocess, hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
m=json.loads((Q/'FIXTURE74-SOURCE73-source1.json').read_text())
assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
out=Q/'RETURN74-SOURCE-SCHEMA.json';assert not out.exists(),'Read receipt before any retry'
d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container']
meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['Config']['Labels']['lajur.owner']=='root'
assert meta['HostConfig']['NetworkMode']=='none'
files=[W/'backend/migrations/0074_purchase_return_sources.sql',W/'backend/migrations/0074_purchase_return_stock.sql']
r=dict(status='INTENT_ROLLBACK_SOURCE_SCHEMA_QA',container=cid,pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def run(sql):return subprocess.run(d+['exec','-i','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=30)
snapshot="""SELECT jsonb_build_object('registry',lajur.registri_koreksi_pembayaran73(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journal',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex')FROM lajur.baris_jurnal x),'purchase',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex')FROM lajur.pembelian_barang_stok x),'source_table_absent',to_regclass('lajur.asal_baris_retur74')IS NULL);"""
save();b=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert b.returncode==0,b.stderr;r['before']=json.loads(b.stdout);save()
tests="""
SET LOCAL ROLE postgres;
DO $test74$
DECLARE h lajur.pembelian_barang_stok%ROWTYPE;s jsonb;src jsonb;bad jsonb;t uuid;doc uuid;number text;
 counts integer:=0;badcount integer:=0;keycount integer;
BEGIN
 FOR h IN SELECT p.* FROM lajur.pembelian_barang_stok p
 WHERE p.jenis='masuk' AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.asal_id)=(p.perusahaan_id,p.id))
 AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.akar_id)=(p.perusahaan_id,p.akar_id)AND x.jenis='masuk'AND x.versi>p.versi) LOOP
  src:=jsonb_build_object('kind','direct_invoice','document_id',h.akar_id,'version_id',h.id,'revision',h.versi);
  s:=lajur._sumber_retur_stok74(h.perusahaan_id,src);
  IF (s->>'invoice_registry_id')::uuid IS DISTINCT FROM h.id OR(s->>'source_total_minor')::bigint IS DISTINCT FROM h.total THEN RAISE EXCEPTION 'Identity/value mismatch';END IF;
  SELECT count(DISTINCT x->>'order_item_id')INTO keycount FROM jsonb_array_elements(s->'items')x;
  IF keycount<>jsonb_array_length(s->'items')THEN RAISE EXCEPTION 'Duplicate stable line key';END IF;
  IF EXISTS(SELECT FROM jsonb_array_elements(s->'items')x WHERE(x->>'credit_minor')::bigint<>(x->>'value_minor')::bigint+(x->>'input_vat_minor')::bigint)THEN RAISE EXCEPTION 'Tax cost decomposition mismatch';END IF;
  BEGIN PERFORM lajur._sumber_retur_stok74(gen_random_uuid(),src);RAISE EXCEPTION 'Cross-company accepted';EXCEPTION WHEN no_data_found THEN badcount:=badcount+1;END;
  BEGIN PERFORM lajur._sumber_retur_stok74(h.perusahaan_id,src||jsonb_build_object('revision',h.versi+1));RAISE EXCEPTION 'Wrong revision accepted';EXCEPTION WHEN SQLSTATE 'P0003'THEN badcount:=badcount+1;END;
  BEGIN PERFORM lajur._sumber_retur_stok74(h.perusahaan_id,src||jsonb_build_object('document_id',gen_random_uuid()));RAISE EXCEPTION 'Wrong root accepted';EXCEPTION WHEN SQLSTATE 'P0003'THEN badcount:=badcount+1;END;
  doc:=gen_random_uuid();
  number:=lajur._header_penyelesaian74(h.perusahaan_id,doc,jsonb_build_object('company_id',h.perusahaan_id,'document_id',doc,'kind','return','source',src),s,h.tanggal);
  IF number IS DISTINCT FROM lajur._header_penyelesaian74(h.perusahaan_id,doc,jsonb_build_object('company_id',h.perusahaan_id,'document_id',doc,'kind','return','source',src),s,h.tanggal)THEN RAISE EXCEPTION 'Header retry differs';END IF;
  IF NOT EXISTS(SELECT FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id,sumber_tagihan65)=(h.perusahaan_id,doc,h.id)AND sumber_internal_id IS NULL)THEN RAISE EXCEPTION 'Registry reference mismatch';END IF;
  counts:=counts+1;
 END LOOP;
 IF counts=0 THEN RAISE EXCEPTION 'No real synthetic source exercised';END IF;
 FOR h IN SELECT * FROM lajur.pembelian_barang_stok WHERE jenis='balik' LOOP
  BEGIN PERFORM lajur._sumber_retur_stok74(h.perusahaan_id,jsonb_build_object('kind','direct_invoice','document_id',h.akar_id,'version_id',h.id,'revision',h.versi));RAISE EXCEPTION 'Inverse source accepted';EXCEPTION WHEN SQLSTATE 'P0003'THEN badcount:=badcount+1;END;
 END LOOP;
 RAISE NOTICE 'Source passes %, negative passes %',counts,badcount;
END $test74$;
SELECT jsonb_build_object('status','PASS_SOURCE_ADAPTER_AND_HEADER_SCHEMA_ONLY','private',NOT EXISTS(SELECT FROM pg_roles r WHERE r.rolcanlogin AND NOT r.rolsuper AND(has_function_privilege(r.oid,'lajur._sumber_retur_stok74(uuid,jsonb)','EXECUTE')OR has_function_privilege(r.oid,'lajur._header_penyelesaian74(uuid,uuid,jsonb,jsonb,date)','EXECUTE'))),'mapped_source_fk',(SELECT count(*)FROM pg_constraint WHERE conrelid='lajur.asal_baris_retur74'::regclass AND contype='f'),'proof_limits',jsonb_build_array('No commit or financial posting','Installer-only execution, not application permissions','Deferred total-participation and writer integration pending'));
"""
p=run('BEGIN;\n'+''.join(f.read_text()+'\n'for f in files)+tests+'ROLLBACK;');(Q/'RETURN74-SOURCE-SCHEMA.stdout.log').write_text(p.stdout);(Q/'RETURN74-SOURCE-SCHEMA.stderr.log').write_text(p.stderr)
r.update(exit=p.returncode,stdout_sha256=hashlib.sha256(p.stdout.encode()).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr.encode()).hexdigest());save()
a=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert a.returncode==0,a.stderr;r['after']=json.loads(a.stdout);r['rollback_unchanged']=r['before']==r['after'];save();assert r['rollback_unchanged']
if p.returncode:r['status']='FAIL_SOURCE_SCHEMA_ROLLED_BACK';save();print(p.stderr[-2400:]);raise SystemExit(p.returncode)
r.update(status='PASS_SOURCE_SCHEMA_AND_ROLLBACK',result=json.loads(p.stdout));save();print(json.dumps({k:v for k,v in r.items()if k not in ['before','after']}))
