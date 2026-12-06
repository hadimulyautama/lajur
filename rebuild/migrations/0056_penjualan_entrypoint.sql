-- PRIVATE CONTRACT ONLY; no installer, HTTP wiring or activation here.
-- UNAPPLIED permission design, for separate review by the release owner:
-- (1) EXECUTE business entry: human company principals A/B only; never identity,
-- PUBLIC or automation. (2) EXECUTE hash-only metadata: identity plus A/B.
-- Both functions must be created/revoked within one atomic migration. Existing
-- 26 internal APIs/helpers stay private. No executable permission grant follows.
CREATE FUNCTION lajur.permintaan_penjualan56(p_operasi text,p_payload jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE allowed text[];required text[];nullable text[];types jsonb;field text;tag text;v jsonb;result jsonb;result_kind text;event_id uuid;
 t uuid;actor uuid;principal_oid oid;row_limit integer:=101;
BEGIN
 IF p_operasi IS NULL OR p_payload IS NULL OR jsonb_typeof(p_payload)<>'object'OR octet_length(p_payload::text)>262144 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Operasi atau isian Penjualan tidak sah';END IF;
 -- Closed constants only; caller never supplies SQL, a function or a principal.
 CASE p_operasi
 WHEN 'pratinjau_tagihan47' THEN allowed:=ARRAY['akar','revisi','raw']::text[];required:=ARRAY['akar','revisi','raw']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_tagihan47' THEN allowed:=ARRAY['akar','revisi','key','raw','fp']::text[];required:=ARRAY['akar','revisi','key','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","key":"uuid","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_koreksi_tagihan47' THEN allowed:=ARRAY['akar','revisi','raw','alasan']::text[];required:=ARRAY['akar','revisi','raw','alasan']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","raw":"raw","alasan":"reason"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_koreksi_tagihan47' THEN allowed:=ARRAY['akar','revisi','key','raw','alasan','fp']::text[];required:=ARRAY['akar','revisi','key','raw','alasan','fp']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","key":"uuid","raw":"raw","alasan":"reason","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_hapus_tagihan47' THEN allowed:=ARRAY['akar','revisi','alasan']::text[];required:=ARRAY['akar','revisi','alasan']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","alasan":"reason"}'::jsonb;result_kind:='preview';
 WHEN 'hapus_tagihan47' THEN allowed:=ARRAY['akar','revisi','key','alasan','fp']::text[];required:=ARRAY['akar','revisi','key','alasan','fp']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","key":"uuid","alasan":"reason","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_penerimaan47' THEN allowed:=ARRAY['tagihan','akar','revisi','aksi','raw']::text[];required:=ARRAY['tagihan','akar','revisi','aksi','raw']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","akar":"uuid","revisi":"int","aksi":"action","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_penerimaan47' THEN allowed:=ARRAY['tagihan','akar','revisi','key','aksi','raw','fp']::text[];required:=ARRAY['tagihan','akar','revisi','key','aksi','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","akar":"uuid","revisi":"int","key":"uuid","aksi":"action","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_dp_penjualan47' THEN allowed:=ARRAY['order','order_revisi','akar','revisi','aksi','raw']::text[];required:=ARRAY['order','order_revisi','akar','revisi','aksi','raw']::text[];nullable:=ARRAY[]::text[];types:='{"order":"uuid","order_revisi":"positive_int","akar":"uuid","revisi":"int","aksi":"action","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_dp_penjualan47' THEN allowed:=ARRAY['order','order_revisi','akar','revisi','key','aksi','raw','fp']::text[];required:=ARRAY['order','order_revisi','akar','revisi','key','aksi','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"order":"uuid","order_revisi":"positive_int","akar":"uuid","revisi":"int","key":"uuid","aksi":"action","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_alokasi_dp47' THEN allowed:=ARRAY['sumber','versi','tagihan','akar','revisi','aksi','raw']::text[];required:=ARRAY['sumber','versi','tagihan','akar','revisi','aksi','raw']::text[];nullable:=ARRAY[]::text[];types:='{"sumber":"uuid","versi":"uuid","tagihan":"uuid","akar":"uuid","revisi":"int","aksi":"action","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_alokasi_dp47' THEN allowed:=ARRAY['sumber','versi','tagihan','akar','revisi','key','aksi','raw','fp']::text[];required:=ARRAY['sumber','versi','tagihan','akar','revisi','key','aksi','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"sumber":"uuid","versi":"uuid","tagihan":"uuid","akar":"uuid","revisi":"int","key":"uuid","aksi":"action","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_retur47' THEN allowed:=ARRAY['tagihan','akar','raw']::text[];required:=ARRAY['tagihan','akar','raw']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","akar":"uuid","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_retur47' THEN allowed:=ARRAY['tagihan','akar','key','raw','fp']::text[];required:=ARRAY['tagihan','akar','key','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","akar":"uuid","key":"uuid","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_koreksi_retur47' THEN allowed:=ARRAY['tagihan','akar','revisi','aksi','raw']::text[];required:=ARRAY['tagihan','akar','revisi','aksi','raw']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","akar":"uuid","revisi":"int","aksi":"action","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_koreksi_retur47' THEN allowed:=ARRAY['tagihan','akar','revisi','key','aksi','raw','fp']::text[];required:=ARRAY['tagihan','akar','revisi','key','aksi','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","akar":"uuid","revisi":"int","key":"uuid","aksi":"action","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'pratinjau_refund47' THEN allowed:=ARRAY['akar','revisi','aksi','jenis','raw']::text[];required:=ARRAY['akar','revisi','aksi','jenis','raw']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","aksi":"action","jenis":"refund_kind","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_refund47' THEN allowed:=ARRAY['akar','revisi','key','aksi','jenis','raw','fp']::text[];required:=ARRAY['akar','revisi','key','aksi','jenis','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"akar":"uuid","revisi":"int","key":"uuid","aksi":"action","jenis":"refund_kind","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
 WHEN 'posisi_tagihan47' THEN allowed:=ARRAY['akar','versi','cutoff']::text[];required:=ARRAY['akar']::text[];nullable:=ARRAY['versi','cutoff']::text[];types:='{"akar":"uuid","versi":"int","cutoff":"date"}'::jsonb;result_kind:='object';
 WHEN 'daftar_tagihan47' THEN allowed:=ARRAY['page','size','query','status']::text[];required:=ARRAY['page','size']::text[];nullable:=ARRAY[]::text[];types:='{"page":"page","size":"size","query":"query","status":"status"}'::jsonb;result_kind:='rows';
 WHEN 'rincian_sumber_tagihan53' THEN allowed:=ARRAY['ids','tagihan']::text[];required:=ARRAY['ids']::text[];nullable:=ARRAY['tagihan']::text[];types:='{"ids":"uuids","tagihan":"uuid"}'::jsonb;result_kind:='object';
 WHEN 'posisi_aksi_penjualan53' THEN allowed:=ARRAY['jenis','akar','versi']::text[];required:=ARRAY['jenis','akar']::text[];nullable:=ARRAY['versi']::text[];types:='{"jenis":"kind","akar":"uuid","versi":"positive_int"}'::jsonb;result_kind:='object';
 WHEN 'posisi_dana_penjualan53' THEN allowed:=ARRAY['sumber','versi']::text[];required:=ARRAY['sumber']::text[];nullable:=ARRAY['versi']::text[];types:='{"sumber":"uuid","versi":"uuid"}'::jsonb;result_kind:='object';
 WHEN 'daftar_dana_pesanan53' THEN allowed:=ARRAY['order','page','limit']::text[];required:=ARRAY['order']::text[];nullable:=ARRAY[]::text[];types:='{"order":"uuid","page":"page","limit":"limit"}'::jsonb;result_kind:='rows';
 WHEN 'daftar_dana_tagihan53' THEN allowed:=ARRAY['tagihan','page','limit']::text[];required:=ARRAY['tagihan']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid","page":"page","limit":"limit"}'::jsonb;result_kind:='rows';
 WHEN 'sumber_retur_tagihan53' THEN allowed:=ARRAY['tagihan']::text[];required:=ARRAY['tagihan']::text[];nullable:=ARRAY[]::text[];types:='{"tagihan":"uuid"}'::jsonb;result_kind:='rows';
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Operasi Penjualan tidak tersedia';END CASE;
 IF p_payload-allowed<>'{}'::jsonb OR NOT(p_payload?&required)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom operasi tidak lengkap atau tidak dikenal';END IF;
 FOR field,tag IN SELECT key,value#>>'{}'FROM jsonb_each(types)LOOP
  IF NOT(p_payload?field)THEN CONTINUE;END IF;v:=p_payload->field;
  IF v='null'::jsonb AND field=ANY(nullable)THEN CONTINUE;END IF;
  IF tag='raw'THEN
   IF jsonb_typeof(v)<>'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian transaksi harus berupa objek';END IF;
  ELSIF tag IN('int','positive_int','page','size','limit')THEN
   IF jsonb_typeof(v)<>'number'OR v::text!~'^(0|[1-9][0-9]{0,9})$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor versi atau halaman tidak sah';END IF;
   IF(v::text)::numeric>2147483646 OR(tag IN('positive_int','page')AND(v::text)::numeric<1)OR(tag='page'AND(v::text)::numeric>100000)
    OR(tag='size'AND(v::text)::numeric NOT IN(10,20,50,100))OR(tag='limit'AND(v::text)::numeric NOT IN(10,20,40,50,100))THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor versi, batas atau halaman di luar pilihan yang sah';END IF;
  ELSIF tag='uuids'THEN
   IF jsonb_typeof(v)<>'array'OR jsonb_array_length(v)NOT BETWEEN 1 AND 40 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu sampai 40 sumber berbeda';END IF;
   IF EXISTS(SELECT FROM jsonb_array_elements(v)x WHERE jsonb_typeof(x)<>'string'OR(x#>>'{}')!~'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber tidak sah';END IF;
   IF(SELECT count(DISTINCT(x#>>'{}')::uuid)FROM jsonb_array_elements(v)x)<>jsonb_array_length(v)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber tidak boleh berulang';END IF;
  ELSE
   IF jsonb_typeof(v)<>'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom operasi harus berupa teks sah';END IF;
   IF tag='uuid'AND(v#>>'{}')!~'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
    OR tag='fp'AND(v#>>'{}')!~'^[0-9a-f]{64}$'OR tag='date'AND(v#>>'{}')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
    OR tag='action'AND(v#>>'{}')NOT IN('buat','ubah','hapus')OR tag='kind'AND(v#>>'{}')NOT IN('penerimaan','uang_muka','alokasi','retur','refund')
    OR tag='refund_kind'AND(v#>>'{}')NOT IN('dp','retur')OR tag='status'AND(v#>>'{}')NOT IN('','belum_dibayar','sebagian','lunas','kredit_pelanggan','dihapus')
    OR tag='query'AND length(v#>>'{}')>160 OR tag='reason'AND length(btrim(v#>>'{}'))NOT BETWEEN 1 AND 1000 THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa identitas, tindakan, tanggal dan ringkasan Penjualan';END IF;
  END IF;
 END LOOP;
 -- Existing manual-admin/session_user auth is a read-only chain. No own writes,
 -- numbering, nonce/doc locks or XID assignment precede a nested Save. Its
 -- awal_manufaktur28 guard remains unchanged and authoritative.
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,actor,principal_oid FROM lajur._konteks_pemesanan44();
 CASE p_operasi
 WHEN 'pratinjau_tagihan47' THEN result:=lajur.pratinjau_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->'raw');
 WHEN 'simpan_tagihan47' THEN event_id:=lajur.simpan_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_koreksi_tagihan47' THEN result:=lajur.pratinjau_koreksi_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->'raw',p_payload->>'alasan');
 WHEN 'simpan_koreksi_tagihan47' THEN event_id:=lajur.simpan_koreksi_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->'raw',p_payload->>'alasan',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_hapus_tagihan47' THEN result:=lajur.pratinjau_hapus_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'alasan');
 WHEN 'hapus_tagihan47' THEN event_id:=lajur.hapus_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'alasan',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_penerimaan47' THEN result:=lajur.pratinjau_penerimaan47((p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'aksi',p_payload->'raw');
 WHEN 'simpan_penerimaan47' THEN event_id:=lajur.simpan_penerimaan47((p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'aksi',p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_dp_penjualan47' THEN result:=lajur.pratinjau_dp_penjualan47((p_payload->>'order')::uuid,(p_payload->>'order_revisi')::integer,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'aksi',p_payload->'raw');
 WHEN 'simpan_dp_penjualan47' THEN event_id:=lajur.simpan_dp_penjualan47((p_payload->>'order')::uuid,(p_payload->>'order_revisi')::integer,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'aksi',p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_alokasi_dp47' THEN result:=lajur.pratinjau_alokasi_dp47((p_payload->>'sumber')::uuid,(p_payload->>'versi')::uuid,(p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'aksi',p_payload->'raw');
 WHEN 'simpan_alokasi_dp47' THEN event_id:=lajur.simpan_alokasi_dp47((p_payload->>'sumber')::uuid,(p_payload->>'versi')::uuid,(p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'aksi',p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_retur47' THEN result:=lajur.pratinjau_retur47((p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,p_payload->'raw');
 WHEN 'simpan_retur47' THEN event_id:=lajur.simpan_retur47((p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'key')::uuid,p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_koreksi_retur47' THEN result:=lajur.pratinjau_koreksi_retur47((p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'aksi',p_payload->'raw');
 WHEN 'simpan_koreksi_retur47' THEN event_id:=lajur.simpan_koreksi_retur47((p_payload->>'tagihan')::uuid,(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'aksi',p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'pratinjau_refund47' THEN result:=lajur.pratinjau_refund47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'aksi',p_payload->>'jenis',p_payload->'raw');
 WHEN 'simpan_refund47' THEN event_id:=lajur.simpan_refund47((p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'aksi',p_payload->>'jenis',p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
 WHEN 'posisi_tagihan47' THEN result:=lajur.posisi_tagihan47((p_payload->>'akar')::uuid,(p_payload->>'versi')::integer,(p_payload->>'cutoff')::date);
 WHEN 'daftar_tagihan47' THEN SELECT coalesce(jsonb_agg(x.value ORDER BY x.ord),'[]'::jsonb)INTO result FROM lajur.daftar_tagihan47((p_payload->>'page')::integer,(p_payload->>'size')::integer,coalesce(p_payload->>'query',''),coalesce(p_payload->>'status',''))WITH ORDINALITY x(value,ord);row_limit:=(p_payload->>'size')::integer+1;
 WHEN 'rincian_sumber_tagihan53' THEN result:=lajur.rincian_sumber_tagihan53((SELECT array_agg((x.value#>>'{}')::uuid ORDER BY x.ord)FROM jsonb_array_elements(p_payload->'ids')WITH ORDINALITY x(value,ord)),(p_payload->>'tagihan')::uuid);
 WHEN 'posisi_aksi_penjualan53' THEN result:=lajur.posisi_aksi_penjualan53(p_payload->>'jenis',(p_payload->>'akar')::uuid,(p_payload->>'versi')::integer);
 WHEN 'posisi_dana_penjualan53' THEN result:=lajur.posisi_dana_penjualan53((p_payload->>'sumber')::uuid,(p_payload->>'versi')::uuid);
 WHEN 'daftar_dana_pesanan53' THEN SELECT coalesce(jsonb_agg(x.value ORDER BY x.ord),'[]'::jsonb)INTO result FROM lajur.daftar_dana_pesanan53((p_payload->>'order')::uuid,(coalesce(p_payload->>'page','1'))::integer,(coalesce(p_payload->>'limit','40'))::integer)WITH ORDINALITY x(value,ord);row_limit:=coalesce((p_payload->>'limit')::integer,40)+1;
 WHEN 'daftar_dana_tagihan53' THEN SELECT coalesce(jsonb_agg(x.value ORDER BY x.ord),'[]'::jsonb)INTO result FROM lajur.daftar_dana_tagihan53((p_payload->>'tagihan')::uuid,(coalesce(p_payload->>'page','1'))::integer,(coalesce(p_payload->>'limit','40'))::integer)WITH ORDINALITY x(value,ord);row_limit:=coalesce((p_payload->>'limit')::integer,40)+1;
 WHEN 'sumber_retur_tagihan53' THEN result:=lajur.sumber_retur_tagihan53((p_payload->>'tagihan')::uuid);row_limit:=40;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Operasi Penjualan tidak tersedia';END CASE;
 IF result IS NULL OR(result_kind IN('preview','object')AND jsonb_typeof(result)<>'object')OR(result_kind='event'AND jsonb_typeof(result)<>'string')
 OR(result_kind='rows'AND jsonb_typeof(result)<>'array')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil kontrak Penjualan tidak sesuai';END IF;
 IF result_kind='rows'AND jsonb_array_length(result)>row_limit THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil daftar melebihi batas halaman';END IF;
 RETURN jsonb_build_object('kind',result_kind,'data',result);
END $$;
REVOKE ALL ON FUNCTION lajur.permintaan_penjualan56(text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.kontrak_penjualan56()RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE registry jsonb;own_hash text;BEGIN
 registry:=lajur.registri_penjualan55();SELECT sha256 INTO own_hash FROM lajur.migrasi_modul WHERE versi='0056_penjualan_entrypoint';
 IF registry IS NULL OR jsonb_typeof(registry)<>'object'OR own_hash IS NULL OR own_hash!~'^[0-9a-f]{64}$'OR own_hash=repeat('0',64)THEN RETURN NULL;END IF;
 IF NOT(registry?&ARRAY['0047_penjualan_fondasi','0048_tagihan_barang','0049_penyelesaian_penjualan','0050_koreksi_retur_penjualan',
 '0051_penjualan_kontrak','0052_penjualan_proof','0053_penjualan_baca','0054_pengiriman_pajak','0055_penjualan_keuangan_proof'])
 OR(registry-ARRAY['0047_penjualan_fondasi','0048_tagihan_barang','0049_penyelesaian_penjualan','0050_koreksi_retur_penjualan',
 '0051_penjualan_kontrak','0052_penjualan_proof','0053_penjualan_baca','0054_pengiriman_pajak','0055_penjualan_keuangan_proof']::text[])<>'{}'::jsonb
 OR EXISTS(SELECT FROM jsonb_each(registry)x WHERE jsonb_typeof(x.value)<>'string'OR(x.value#>>'{}')!~'^[0-9a-f]{64}$'OR x.value#>>'{}'=repeat('0',64))THEN RETURN NULL;END IF;
 RETURN jsonb_build_object('kind','metadata','data',registry||jsonb_build_object('0056_penjualan_entrypoint',own_hash));
END $$;
REVOKE ALL ON FUNCTION lajur.kontrak_penjualan56()FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
