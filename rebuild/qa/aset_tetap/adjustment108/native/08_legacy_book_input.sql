-- Exact base108 original reader SHA256 65248f897564767580b7fb9dd0023c21260e0cfbccf02b22c4ba47451cc8e5ef

CREATE FUNCTION lajur._asal_buku_penyesuaian_aset(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;item lajur.aset_register%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;
 plan lajur.rencana_susut_aset_kandidat%ROWTYPE;job lajur.jadwal_susut63%ROWTYPE;
 recognized lajur.event_nonstok_kandidat%ROWTYPE;checked record;
 n integer:=0;cnt integer;sum_value numeric;residual bigint;months integer;start_day date;stop_day date;last_day date;pending date;
 bind jsonb;component jsonb;BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(NULL)k;
 SELECT * INTO item FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_asset);
 IF item.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF EXISTS(SELECT FROM lajur.retur_aset_efektif74 r WHERE(r.perusahaan_id,r.aset_id)=(t,p_asset))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset sudah diretur; gunakan rekonsiliasi retur asli';END IF;
 IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,p_asset))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi rencana asal harus diselesaikan berjejak sebelum revisi';END IF;
 SELECT origin_book.* INTO checked FROM(
WITH acquisition AS(
 SELECT h.perusahaan_id,h.aset_id,h.id FROM lajur.perolehan_nonstok_kandidat h
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND h.aset_id=ANY(ARRAY[p_asset])),
 recognition AS(
 SELECT h.aset_id,count(*)AS n,sum(e.jumlah)AS amount,bool_and(EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =(e.perusahaan_id,e.jurnal_id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('AT',e.id,'catat')
 AND number.asal_jurnal IS NOT DISTINCT FROM NULL::uuid
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))=CASE WHEN e.snapshot->>'kontrak_ppn'='66'AND (e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint>0 THEN 3 ELSE 2 END
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->>'debit',e.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->>'kredit',0,CASE WHEN e.snapshot->>'kontrak_ppn'='66'THEN(e.snapshot->'ppn_unit'->>'bruto')::bigint ELSE e.jumlah END))AND(e.snapshot->>'kontrak_ppn'IS DISTINCT FROM'66'OR(
 (e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint>=0 AND(e.snapshot->'ppn_unit'->>'basis')::bigint=e.jumlah
 AND(e.snapshot->'ppn_unit'->>'bruto')::bigint=e.jumlah+(e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint
 AND(e.snapshot->'ppn_unit'->>'bruto')::bigint=(e.snapshot->'ppn_unit'->>'neto')::bigint+(e.snapshot->'ppn_unit'->>'ppn')::bigint
 AND(e.snapshot->'ppn_unit'->>'akun_aset',e.snapshot->'ppn_unit'->>'akun_utang')=(e.snapshot->>'debit',e.snapshot->>'kredit')
 AND EXISTS(SELECT FROM lajur.pengakuan_unit_pembelian65 x JOIN lajur.peristiwa_pembelian_aset65 p
 ON(p.perusahaan_id,p.id,p.dokumen_id)=(x.perusahaan_id,x.peristiwa_id,x.dokumen_id)
 WHERE(x.perusahaan_id,x.pengakuan_anak,x.unit_id,x.basis)=(e.perusahaan_id,e.id,(e.snapshot->'ppn_unit'->>'unit')::uuid,e.jumlah)
 AND p.jenis='akui'AND p.snapshot->>'kontrak_ppn'='66'
 AND EXISTS(SELECT FROM jsonb_array_elements(p.snapshot->'basis_unit')b WHERE b=e.snapshot->'ppn_unit'))
 AND((e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint=0 OR((e.snapshot->'ppn_unit'->>'akun_pajak')<>ALL(ARRAY[e.snapshot->>'debit',e.snapshot->>'kredit',e.snapshot->'ppn_unit'->>'akun_dp'])
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->'ppn_unit'->>'akun_pajak',(e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint,0))))))))AS valid
 FROM acquisition h JOIN lajur.event_nonstok_kandidat e
 ON(e.perusahaan_id,e.perolehan_id,e.jenis)=(h.perusahaan_id,h.id,'akui')
 WHERE NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(e.perusahaan_id,e.id))
 GROUP BY h.aset_id),
 depreciation AS(
 SELECT e.aset_id,sum(e.jumlah)AS amount,bool_and(EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =(e.perusahaan_id,e.jurnal_id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('SUSUT',e.id,'catat')
 AND number.asal_jurnal IS NOT DISTINCT FROM NULL::uuid
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))=2
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->'binding'->'profil'->>'akun_beban',e.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->'binding'->'profil'->>'akun_akumulasi',0,e.jumlah))))AS valid
 FROM lajur.entry_susut_kandidat e WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND e.aset_id=ANY(ARRAY[p_asset])
 GROUP BY e.aset_id),
 reversed AS(
 SELECT r.aset_id,sum(r.jumlah)AS amount,
 bool_and(r.snapshot->'entry'=to_jsonb(e)AND r.jumlah=e.jumlah AND r.tanggal=e.tanggal AND(EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =(r.perusahaan_id,r.jurnal_id,r.tanggal,r.permintaan_id,r.pengguna_id,r.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('SUSUT',r.id,'balik')
 AND number.asal_jurnal IS NOT DISTINCT FROM r.asal_id
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))=2
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,r.snapshot->'entry'->'snapshot'->'binding'->'profil'->>'akun_akumulasi',r.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,r.snapshot->'entry'->'snapshot'->'binding'->'profil'->>'akun_beban',0,r.jumlah)))))AS valid
 FROM lajur.koreksi_susut_kandidat r JOIN lajur.entry_susut_kandidat e
 ON(e.perusahaan_id,e.aset_id,e.id)=(r.perusahaan_id,r.aset_id,r.asal_id)
 WHERE r.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND r.aset_id=ANY(ARRAY[p_asset])GROUP BY r.aset_id)
 SELECT h.aset_id,h.id,coalesce(rec.n,0),rec.amount,coalesce(dep.amount,0)-coalesce(inv.amount,0),
 coalesce(rec.valid,false)AND coalesce(dep.valid,true)AND coalesce(inv.valid,true)
 FROM acquisition h LEFT JOIN recognition rec ON rec.aset_id=h.aset_id
 LEFT JOIN depreciation dep ON dep.aset_id=h.aset_id LEFT JOIN reversed inv ON inv.aset_id=h.aset_id
 )origin_book(asset_id,acquisition_id,recognition_count,cost,accumulated,valid);
 IF checked.asset_id IS NULL OR checked.recognition_count<>1 OR checked.valid IS DISTINCT FROM true
 OR checked.cost NOT BETWEEN 1 AND 100000000000000 OR checked.accumulated NOT BETWEEN 0 AND checked.cost THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan asal dan jurnalnya belum terverifikasi';END IF;
 SELECT * INTO profile FROM lajur.profil_akun_aset62 p WHERE(p.perusahaan_id,p.aset_id)=(t,p_asset)ORDER BY p.revisi DESC LIMIT 1;
 IF profile.aset_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Profil akun asal tidak tersedia';END IF;
 SELECT * INTO STRICT recognized FROM lajur.event_nonstok_kandidat e
 WHERE(e.perusahaan_id,e.perolehan_id,e.jenis)=(t,checked.acquisition_id,'akui')
 AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,e.id));
 IF(recognized.snapshot->>'debit',recognized.snapshot->>'kredit')IS DISTINCT FROM(profile.akun_aset,profile.akun_utang)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun pengakuan asal berubah';END IF;
 SELECT * INTO plan FROM lajur.rencana_susut_aset_kandidat p WHERE(p.perusahaan_id,p.aset_id)=(t,p_asset);
 SELECT * INTO job FROM lajur.jadwal_susut63 j WHERE(j.perusahaan_id,j.aset_id)=(t,p_asset);
 SELECT max(e.tanggal)INTO last_day FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset);
 IF item.mode='dengan'AND plan.id IS NOT NULL THEN
  IF job.id IS NULL OR(job.rencana_id,plan.perolehan_id,plan.pengakuan_id,plan.basis)
  IS DISTINCT FROM(plan.id,checked.acquisition_id,recognized.id,checked.cost)
  OR(plan.konfigurasi->>'metode',plan.konfigurasi->>'prorata')IS DISTINCT FROM('garis_lurus','bulan_penuh')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rencana asal tidak lengkap atau berubah';END IF;
  residual:=(plan.konfigurasi->>'residu')::bigint;months:=(plan.konfigurasi->>'umur_bulan')::integer;start_day:=plan.tanggal_mulai;
  SELECT coalesce(max(e.ordinal),0),count(*),coalesce(sum(e.jumlah),0)INTO n,cnt,sum_value FROM lajur.pelaksanaan_susut63 e
   WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset)AND e.jenis IN('berhasil','nol');
  IF n<>cnt OR n>months OR sum_value<>checked.accumulated
   OR sum_value<>round((checked.cost-residual)::numeric*n/months)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ordinal, akumulasi dan sumber jadwal asal tidak cocok';END IF;
  IF EXISTS(SELECT FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.jenis IN('berhasil','nol')AND(
   x.jadwal_id<>job.id OR x.tanggal<>lajur.tanggal_susut63(start_day,x.ordinal)
   OR x.jumlah<>round((checked.cost-residual)::numeric*x.ordinal/months)-round((checked.cost-residual)::numeric*(x.ordinal-1)/months)
   OR(x.jenis='berhasil'AND NOT EXISTS(SELECT FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id,e.jurnal_id,e.tanggal,e.jumlah)=(t,p_asset,x.jurnal_id,x.tanggal,x.jumlah)))))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt jadwal asal tidak cocok dengan jurnal';END IF;
  SELECT(x.payload->'data'->>'efektif')::date INTO stop_day FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_asset,'hentikan');
  IF n<months THEN pending:=lajur.tanggal_susut63(start_day,n+1);END IF;
  IF stop_day IS NOT NULL AND pending>=stop_day THEN pending:=NULL;END IF;
 ELSIF checked.accumulated<>0 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akumulasi asal tanpa rencana perlu rekonsiliasi, bukan asumsi saldo awal';
 END IF;
 -- Exact original journal validations are retained from the immutable baseline
 -- reader above. Store compact hashes of immutable source/plan/GL evidence,
 -- not display-name/readiness/clock/acting-user fields or an unbounded array.
 bind:=jsonb_build_object('asset',p_asset,'mode',item.mode,'acquisition',checked.acquisition_id,
  'cost',checked.cost,'accumulated',checked.accumulated,
  'recognition',encode(sha256(convert_to(to_jsonb(recognized)::text,'UTF8')),'hex'),
  'profile',to_jsonb(profile),'legacy_plan',to_jsonb(plan),'legacy_job',to_jsonb(job),'posted_ordinal',n,'stop',stop_day,
  'entries',(SELECT encode(sha256(convert_to(coalesce(string_agg(
    encode(sha256(convert_to(jsonb_build_array(e.id,e.periode,e.tanggal,e.jumlah,e.permintaan_id,e.pengguna_id,e.review_id,e.jurnal_id,e.payload->'fingerprint')::text,'UTF8')),'hex'),
    ''ORDER BY e.periode),''),'UTF8')),'hex')
   FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset)));
 component:=jsonb_build_object('id',p_asset,'name',item.nama,'cost',checked.cost,'accumulated',checked.accumulated,
  'residual',residual,'months',months,'start',start_day,'stop',stop_day,'predecessor',NULL,
  'opening_accumulated',CASE WHEN start_day IS NOT NULL THEN 0 ELSE checked.accumulated END,'posted_months',n,'plan_id',NULL);
 RETURN jsonb_build_object('company',t,'asset',p_asset,'name',item.nama,'mode',item.mode,'version',0,'effective',recognized.tanggal,
  'cost',checked.cost,'accumulated',checked.accumulated,'components',jsonb_build_array(component),
  'asset_account',profile.akun_aset,'advance_account',profile.akun_dp,'payable_account',profile.akun_utang,
  'accumulated_account',profile.akun_akumulasi,'expense_account',profile.akun_beban,
  'method',CASE WHEN item.mode='dengan'THEN'garis_lurus'END,'prorata',CASE WHEN item.mode='dengan'THEN'bulan_penuh'END,
  'ready',item.tanggal_siap,'plan_reviewed',false,'last_posted',last_day,'pending_old',pending,'disposed',false,'verified',true,'binding',bind);
END $$;
REVOKE ALL ON FUNCTION lajur._asal_buku_penyesuaian_aset(uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
