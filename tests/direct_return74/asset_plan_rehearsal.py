"""Private planner unit rehearsal, rollback-only on the owned synthetic fixture.
Positive inputs use actual synthetic recognition/unit/GL facts, not fabricated GL.
This is not application authorization, posting or release QA.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';p=argparse.ArgumentParser();p.add_argument('--attempt',type=int,required=True);a=p.parse_args();assert 1<=a.attempt<=99
o=Q/f'ASSET74-PLAN-REHEARSAL-v{a.attempt}.json';assert not o.exists();m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_READ_PROTOTYPE';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
source=W/'backend/migrations/0074_purchase_return_assets.sql';plan=W/'backend/migrations/0074_purchase_return_asset_plan.sql';s=source.read_text();s=s[s.index('CREATE FUNCTION lajur._nilai_buku_retur_aset74'):].replace('CREATE FUNCTION lajur._nilai_buku_retur_aset74','CREATE OR REPLACE FUNCTION lajur._nilai_buku_retur_aset74',1)
snapshot="SELECT jsonb_build_object('tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'book_body',(SELECT md5(prosrc)FROM pg_proc WHERE oid='lajur._nilai_buku_retur_aset74(uuid,jsonb,date)'::regprocedure),'planner_absent',to_regprocedure('lajur._valuasi_retur_aset74(uuid,date,jsonb,text,text,text)')IS NULL);"
def run(raw):return subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=raw,text=True,capture_output=True,timeout=60)
b=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert b.returncode==0,b.stderr;r=dict(status='INTENT_PRIVATE_ASSET_PLANNER_ROLLBACK',before=json.loads(b.stdout),pins={x.name:hashlib.sha256(x.read_bytes()).hexdigest()for x in[source,plan]},full_ci=False,beta_touched=False,posting_tested=False,api_browser_tested=False);o.write_text(json.dumps(r,indent=2)+'\n')
tests="""
SET LOCAL ROLE postgres;
DO $test_asset_plan74$
DECLARE u record;item jsonb;rows jsonb;value jsonb;expected_cost bigint;expected_vat bigint;expected_accum bigint;
 day date:=(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date;credit text;gain text;count_positive integer:=0;
 count_capitalized integer:=0;count_separate integer:=0;count_held integer:=0;negative integer:=0;holds jsonb:='[]';
BEGIN
 FOR u IN SELECT i.perusahaan_id,i.unit_id,i.aset_id,i.perolehan_id,p.pengakuan_anak,child.jumlah,
  child.snapshot,child.tanggal
 FROM lajur.identitas_unit_pembelian65 i JOIN lajur.pengakuan_unit_pembelian65 p
 ON(p.perusahaan_id,p.dokumen_id,p.unit_id)=(i.perusahaan_id,i.dokumen_id,i.unit_id)
 JOIN lajur.event_nonstok_kandidat child ON(child.perusahaan_id,child.id,child.jenis)=(p.perusahaan_id,p.pengakuan_anak,'akui')
 WHERE NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(child.perusahaan_id,child.id))
 ORDER BY i.perusahaan_id,i.unit_id LOOP
  expected_cost:=u.jumlah;expected_vat:=coalesce((u.snapshot->'ppn_unit'->>'ppn_masukan')::bigint,0);
  item:=jsonb_build_object('order_item_id',u.unit_id,'asset_unit_id',u.unit_id,'asset_id',u.aset_id,
   'acquisition_id',u.perolehan_id,'recognition_child_id',u.pengakuan_anak,'value_minor',u.jumlah::text,
   'input_vat_minor',expected_vat::text,'credit_minor',(u.jumlah+expected_vat)::text,
   'asset_account',u.snapshot->>'debit','input_vat_account',CASE WHEN u.snapshot->'ppn_unit'->>'kredit_ppn'='masukan'THEN u.snapshot->'ppn_unit'->>'akun_pajak'END,
   'quantity','1','base_quantity','1');
  SELECT kode INTO credit FROM lajur.rekening r WHERE r.perusahaan_id=u.perusahaan_id AND r.aktif
   AND r.kategori='aset'AND r.saldo_normal='debit'AND r.kode<>u.snapshot->>'debit'
   AND r.kode IS DISTINCT FROM item->>'input_vat_account'
   AND NOT EXISTS(SELECT FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(u.perusahaan_id,u.aset_id)
    AND e.snapshot->'binding'->'profil'->>'akun_akumulasi'=r.kode)
   AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)
   ORDER BY kode LIMIT 1;
  SELECT kode INTO gain FROM lajur.rekening r WHERE r.perusahaan_id=u.perusahaan_id AND r.aktif
   AND r.kategori='pendapatan'AND r.saldo_normal='kredit'
   AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)
   AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 z WHERE(z.perusahaan_id,z.kode)=(r.perusahaan_id,r.kode))ORDER BY kode LIMIT 1;
  IF credit IS NULL THEN RAISE EXCEPTION 'Missing synthetic credit account';END IF;
  BEGIN
   value:=lajur._valuasi_retur_aset74(u.perusahaan_id,day,jsonb_build_array(item),credit,gain,'create');
  EXCEPTION WHEN SQLSTATE'P0003'THEN
   holds:=holds||jsonb_build_array(jsonb_build_object('asset',u.aset_id,'reason',SQLERRM));count_held:=count_held+1;CONTINUE;
  END;
  SELECT coalesce((SELECT sum(jumlah)FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(u.perusahaan_id,u.aset_id)AND e.tanggal<day),0)
   -coalesce((SELECT sum(jumlah)FROM lajur.koreksi_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(u.perusahaan_id,u.aset_id)AND e.tanggal<day),0)INTO expected_accum;
  IF(value->>'total_minor')::bigint<>expected_cost+expected_vat
   OR(value->>'asset_cost_minor')::bigint<>expected_cost
   OR(value->>'input_vat_minor')::bigint<>expected_vat
   OR(value->>'carrying_minor')::bigint<>expected_cost-expected_accum
   OR(value->>'gain_minor')::bigint<>expected_accum
   OR(SELECT coalesce(sum((j->>'debit_minor')::bigint),0)FROM jsonb_array_elements(value->'journal')j)
      <>expected_cost+expected_vat+expected_accum THEN RAISE EXCEPTION 'Independent cost/GL oracle differs';END IF;
  count_positive:=count_positive+1;
  IF expected_vat>0 THEN count_separate:=count_separate+1;END IF;
  IF u.snapshot->'ppn_unit'->>'kredit_ppn'='aset'THEN count_capitalized:=count_capitalized+1;END IF;
  BEGIN PERFORM lajur._valuasi_retur_aset74(u.perusahaan_id,day,jsonb_build_array(item,item),credit,gain,'create');RAISE EXCEPTION 'Duplicate unit accepted';EXCEPTION WHEN SQLSTATE'22023'THEN negative:=negative+1;END;
  BEGIN PERFORM lajur._valuasi_retur_aset74(u.perusahaan_id,day,jsonb_build_array(jsonb_set(item,'{quantity}','"0.5"')),credit,gain,'create');RAISE EXCEPTION 'Fractional identity accepted';EXCEPTION WHEN SQLSTATE'22023'THEN negative:=negative+1;END;
  BEGIN PERFORM lajur._valuasi_retur_aset74(u.perusahaan_id,day,jsonb_build_array(jsonb_set(item,'{credit_minor}',to_jsonb((expected_cost+expected_vat+1)::text))),credit,gain,'create');RAISE EXCEPTION 'Repricing accepted';EXCEPTION WHEN SQLSTATE'P0003'THEN negative:=negative+1;END;
 END LOOP;
 IF count_positive=0 OR count_separate=0 OR count_capitalized=0 THEN RAISE EXCEPTION 'Missing positive VAT treatment classes';END IF;
 RAISE NOTICE 'PLANNER_COUNTS %',jsonb_build_object('positive',count_positive,'separate_vat',count_separate,'capitalized_vat',count_capitalized,'held',count_held,'negative',negative,'holds',holds);
END $test_asset_plan74$;
SELECT jsonb_build_object('status','PASS_PRIVATE_ASSET_PLANNER_UNIT_ROLLBACK_ONLY','private',NOT EXISTS(SELECT FROM pg_roles r WHERE r.rolcanlogin AND NOT r.rolsuper
 AND has_function_privilege(r.oid,'lajur._valuasi_retur_aset74(uuid,date,jsonb,text,text,text)','EXECUTE')),'posting_tested',false,'app_rbac_tested',false);
"""
x=run('BEGIN;SET LOCAL ROLE lajur_pilot_owner;\n'+s+'\n'+plan.read_text()+'\n'+tests+'ROLLBACK;');o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);after=run('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert after.returncode==0,after.stderr;r.update(exit=x.returncode,after=json.loads(after.stdout));r['rollback_unchanged']=r['before']==r['after'];r['status']='PASS_ASSET_PLANNER_UNIT_AND_ROLLBACK'if x.returncode==0 else'FAIL_ASSET_PLAN_ROLLED_BACK';r['result']=json.loads(x.stdout)if x.returncode==0 else None;o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));print(x.stderr[:2600]);assert r['rollback_unchanged'];raise SystemExit(x.returncode)
