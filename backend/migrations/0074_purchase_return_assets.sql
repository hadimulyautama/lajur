-- Noninventory source adapter for the SAME settlement69 engine.
-- Inactive fragment until the common planner, proof, register and worker agree.
-- No register deletion, acquisition reversal, stock row or journal writer here.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.item_retur_aset74(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,
 unit_id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 200),
 tagihan_id uuid NOT NULL,versi_dokumen uuid NOT NULL,revisi_dokumen integer NOT NULL,
 pengakuan_id uuid NOT NULL,snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,unit_id),UNIQUE(perusahaan_id,dokumen_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi)
  REFERENCES lajur.versi_penyelesaian69(perusahaan_id,dokumen_id,revisi),
 FOREIGN KEY(perusahaan_id,dokumen_id,tagihan_id)
  REFERENCES lajur.dokumen_penyelesaian69(perusahaan_id,id,sumber_tagihan65),
 FOREIGN KEY(perusahaan_id,tagihan_id,revisi_dokumen,versi_dokumen)
  REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,pengakuan_id,unit_id)
  REFERENCES lajur.pengakuan_unit_pembelian65(perusahaan_id,peristiwa_id,unit_id),
 FOREIGN KEY(perusahaan_id,tagihan_id,unit_id)
  REFERENCES lajur.identitas_unit_pembelian65(perusahaan_id,dokumen_id,unit_id)
);
ALTER TABLE lajur.item_retur_aset74 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.item_retur_aset74 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.item_retur_aset74
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.item_retur_aset74 FROM PUBLIC;
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.item_retur_aset74
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

-- One journal/number proof shared by acquisition and depreciation adapters.
CREATE FUNCTION lajur._bukti_jurnal_aset74(t uuid,event uuid,journal uuid,key uuid,actor uuid,
 day date,machine text,leg text,original_journal uuid,expected jsonb)RETURNS boolean
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $proof74$
 SELECT coalesce(machine IN('AT','SUSUT')AND leg IN('catat','balik')
 AND jsonb_typeof(expected)='array'AND jsonb_array_length(expected)BETWEEN 2 AND 40
 AND EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 JOIN lajur.audit_posting audit ON(audit.perusahaan_id,audit.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,audit.pengguna_id)
  =(t,journal,day,key,actor,event,1,actor)
 AND(number.mesin,number.peristiwa_id,number.kaki)=(machine,event,leg)
 AND number.asal_jurnal IS NOT DISTINCT FROM original_journal
 AND number.tahun=extract(year FROM day)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,journal))=jsonb_array_length(expected)
 AND(SELECT jsonb_agg(jsonb_build_array(b.akun,b.debit,b.kredit)ORDER BY b.akun,b.debit,b.kredit)
  FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,journal))
 IS NOT DISTINCT FROM(SELECT jsonb_agg(jsonb_build_array(x->>'account',(x->>'debit_minor')::bigint,(x->>'credit_minor')::bigint)
  ORDER BY x->>'account',(x->>'debit_minor')::bigint,(x->>'credit_minor')::bigint)FROM jsonb_array_elements(expected)x)),false)
$proof74$;
REVOKE ALL ON FUNCTION lajur._bukti_jurnal_aset74(uuid,uuid,uuid,uuid,uuid,date,text,text,uuid,jsonb)FROM PUBLIC;

CREATE FUNCTION lajur._sumber_retur_aset74(t uuid,src jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $asset74$
DECLARE parent record;v lajur.versi_dokumen_pembelian65%ROWTYPE;
 e lajur.peristiwa_pembelian_aset65%ROWTYPE;u record;tax jsonb;basis_line jsonb;
 rows jsonb:='[]';cost bigint;net bigint;vat bigint;gross bigint;separate_vat bigint;
 tax_account text;asset_account text;total numeric:=0;source_lines jsonb;
BEGIN
 IF jsonb_typeof(src)IS DISTINCT FROM'object'OR src->>'kind'IS DISTINCT FROM'asset_invoice'
 OR src->>'document_id'IS NULL OR src->>'version_id'IS NULL OR src->>'revision'IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber retur unit aset tidak sesuai';END IF;
 SELECT * INTO STRICT parent FROM lajur._sumber_tagihan_pembelian65(t,(src->>'document_id')::uuid);
 IF parent.snapshot->'sumber_tagihan65'->>'jenis'IS DISTINCT FROM'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih tagihan pembelian aset yang masih aktif';END IF;
 SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65
 WHERE(perusahaan_id,dokumen_id,id)=(t,parent.id,(parent.snapshot->'sumber_tagihan65'->>'versi')::uuid);
 SELECT * INTO STRICT e FROM lajur.peristiwa_pembelian_aset65
 WHERE(perusahaan_id,dokumen_id,id,jenis)=(t,parent.id,(parent.snapshot->'sumber_tagihan65'->>'pengakuan')::uuid,'akui');
 IF (v.id,v.revisi)IS DISTINCT FROM((src->>'version_id')::uuid,(src->>'revision')::integer)
 OR v.status<>'disetujui'OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inv
  WHERE(inv.perusahaan_id,inv.asal_id)=(t,e.id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi tagihan atau pengakuan aset sudah berubah';END IF;
 FOR u IN SELECT unit_identity.unit_id,unit_identity.aset_id,unit_identity.perolehan_id,p.pengakuan_anak,p.basis,
  child.jumlah,child.jurnal_id,child.tanggal,child.permintaan_id,child.pengguna_id,child.snapshot AS child_snapshot,
  received.urutan,received.snapshot AS received_snapshot,received.serial,received.lokasi
 FROM lajur.pengakuan_unit_pembelian65 p
 JOIN lajur.identitas_unit_pembelian65 unit_identity ON(unit_identity.perusahaan_id,unit_identity.dokumen_id,unit_identity.unit_id)=(p.perusahaan_id,p.dokumen_id,p.unit_id)
 JOIN lajur.unit_penerimaan_pembelian65 received
  ON(received.perusahaan_id,received.dokumen_id,received.revisi,received.id)=(unit_identity.perusahaan_id,unit_identity.dokumen_id,unit_identity.revisi_penerimaan,unit_identity.unit_id)
 JOIN lajur.event_nonstok_kandidat child ON(child.perusahaan_id,child.id,child.jenis)=(p.perusahaan_id,p.pengakuan_anak,'akui')
 WHERE(p.perusahaan_id,p.dokumen_id,p.peristiwa_id)=(t,parent.id,e.id)
 ORDER BY received.urutan,unit_identity.unit_id LOOP
  IF u.jumlah IS DISTINCT FROM u.basis OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv
   WHERE(inv.perusahaan_id,inv.asal_id)=(t,u.pengakuan_anak))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan unit aset tidak mempunyai jurnal sumber yang utuh';END IF;
  SELECT b INTO STRICT basis_line FROM jsonb_array_elements(e.snapshot->'basis_unit')b WHERE(b->>'unit')::uuid=u.unit_id;
  tax:=u.child_snapshot->'ppn_unit';cost:=u.basis;
  IF (e.snapshot->>'kontrak_ppn'='66')IS DISTINCT FROM(u.child_snapshot->>'kontrak_ppn'='66')
  OR(e.snapshot->>'kontrak_ppn'='66'AND tax IS DISTINCT FROM basis_line)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak unit tidak sama dengan pengakuan induk';END IF;
  net:=CASE WHEN tax IS NULL THEN cost ELSE(tax->>'neto')::bigint END;
  vat:=CASE WHEN tax IS NULL THEN 0 ELSE(tax->>'ppn')::bigint END;
  gross:=CASE WHEN tax IS NULL THEN cost ELSE(tax->>'bruto')::bigint END;
  separate_vat:=CASE WHEN tax IS NULL THEN 0 ELSE(tax->>'ppn_masukan')::bigint END;
  tax_account:=CASE WHEN separate_vat>0 OR tax->>'kredit_ppn'='masukan'THEN tax->>'akun_pajak'END;
  asset_account:=u.child_snapshot->>'debit';
  PERFORM lajur._komponen_pajak74(net,vat,gross,cost,
   CASE WHEN tax_account IS NOT NULL THEN'separate'WHEN tax IS NOT NULL THEN'capitalized'ELSE'none'END,tax_account);
  IF (basis_line->>'basis')::bigint IS DISTINCT FROM cost
  OR (basis_line->>'akun_aset')IS DISTINCT FROM asset_account
  OR cost+separate_vat IS DISTINCT FROM gross THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen unit tidak cocok dengan pengakuan tagihan asal';END IF;
  source_lines:=jsonb_build_array(jsonb_build_object('account',asset_account,'debit_minor',cost::text,'credit_minor','0'),
   jsonb_build_object('account',u.child_snapshot->>'kredit','debit_minor','0','credit_minor',gross::text));
  IF separate_vat>0 THEN source_lines:=source_lines||jsonb_build_array(jsonb_build_object('account',tax_account,'debit_minor',separate_vat::text,'credit_minor','0'));END IF;
  IF NOT lajur._bukti_jurnal_aset74(t,u.pengakuan_anak,u.jurnal_id,u.permintaan_id,u.pengguna_id,u.tanggal,'AT','catat',NULL,source_lines)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal pengakuan unit tidak cocok dengan komponen sumber';END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('order_item_id',u.unit_id,'asset_unit_id',u.unit_id,
   'asset_id',u.aset_id,'acquisition_id',u.perolehan_id,'recognition_event_id',e.id,
   'recognition_child_id',u.pengakuan_anak,'source_ordinal',u.urutan,
   'label',u.received_snapshot->'sumber'->>'nama','serial',u.serial,'location',u.lokasi,
   'source_unit','unit aset','base_unit','unit aset','quantity','1','base_quantity','1',
   'value_minor',cost::text,'net_minor',net::text,'input_vat_minor',separate_vat::text,
   'credit_minor',gross::text,'asset_account',asset_account,'input_vat_account',tax_account,
   'source_snapshot',u.child_snapshot,'tax_snapshot',tax,'unit_snapshot',u.received_snapshot,
   'api_tax',CASE WHEN tax->'data_pajak'IS NOT NULL AND tax->'data_pajak'<>'null'::jsonb THEN jsonb_build_object(
    'treatment',CASE WHEN tax->>'kredit_ppn'='masukan'THEN'masukan'ELSE'aset'END,
    'label',tax->'data_pajak'->>'nama','rate',tax->'data_pajak'->>'tarif',
    'net_minor',net::text,'vat_minor',vat::text,'gross_minor',gross::text,
    'reference',tax->'data_pajak'->>'referensi_bukti')END));
  total:=total+gross;
 END LOOP;
 IF jsonb_array_length(rows)NOT BETWEEN 1 AND 200 OR total IS DISTINCT FROM parent.total::numeric THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah unit dan total tagihan aset tidak cocok';END IF;
 RETURN jsonb_build_object('source_kind','asset_invoice','effect_kind','asset','invoice_registry_id',parent.id,
  'source_document',v.dokumen_id,'source_version',v.id,'source_revision',v.revisi,
  'recognition_event_id',e.id,'source_number',parent.nomor,'source_date',e.tanggal,
  'invoice_date',parent.snapshot->'sumber_tagihan65'->>'tanggal_invoice',
  'supplier',parent.snapshot->'pemasok','source_total_minor',total::text,'items',rows);
END $asset74$;
REVOKE ALL ON FUNCTION lajur._sumber_retur_aset74(uuid,jsonb)FROM PUBLIC;

-- Historical carrying value of ONE real acquisition unit. Settlement balances
-- remain on the parent invoice registry; they are not apportioned per asset.
CREATE FUNCTION lajur._nilai_buku_retur_aset74(t uuid,item jsonb,day date)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $book74$
DECLARE source lajur.event_nonstok_kandidat%ROWTYPE;plan lajur.rencana_susut_aset_kandidat%ROWTYPE;
 asset uuid:=(item->>'asset_id')::uuid;acquisition uuid:=(item->>'acquisition_id')::uuid;
 cost bigint:=(item->>'value_minor')::bigint;depreciation numeric;reversed numeric;
 cutoff date;stop_id uuid;accumulation_account text;accounts integer;history jsonb;
BEGIN
 IF t IS NULL OR day IS NULL OR NOT isfinite(day)OR asset IS NULL OR acquisition IS NULL
 OR cost IS NULL OR cost<0 OR cost>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tanggal nilai buku aset tidak sah';END IF;
 SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat
 WHERE(perusahaan_id,id,perolehan_id,jenis)=(t,(item->>'recognition_child_id')::uuid,acquisition,'akui');
 IF source.jumlah IS DISTINCT FROM cost OR(source.snapshot->>'debit')IS DISTINCT FROM item->>'asset_account'
 OR source.tanggal>day OR NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat
  WHERE(perusahaan_id,id,aset_id)=(t,acquisition,asset))
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,source.id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan unit atau tanggal retur tidak lagi sesuai';END IF;
 -- Same conservative boundary as the existing permanent-stop contract63.
 -- Never silently recalculate or remove depreciation already posted at/after day.
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,asset)AND tanggal>=day)
 OR EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,asset)AND tanggal>=day)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada penyusutan pada atau setelah tanggal retur; tangani koreksi terkait lebih dahulu';END IF;
 SELECT coalesce(sum(jumlah),0)INTO depreciation FROM lajur.entry_susut_kandidat
 WHERE(perusahaan_id,aset_id)=(t,asset)AND tanggal<day;
 SELECT coalesce(sum(jumlah),0)INTO reversed FROM lajur.koreksi_susut_kandidat
 WHERE(perusahaan_id,aset_id)=(t,asset)AND tanggal<day;
 IF reversed>depreciation OR depreciation-reversed>cost THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akumulasi penyusutan unit tidak cocok dengan biaya perolehan';END IF;
 SELECT count(DISTINCT snapshot->'binding'->'profil'->>'akun_akumulasi'),
  min(snapshot->'binding'->'profil'->>'akun_akumulasi')INTO accounts,accumulation_account
 FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,asset)AND tanggal<day;
 IF depreciation-reversed>0 AND(accounts<>1 OR accumulation_account IS NULL)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun akumulasi historis unit tidak tunggal atau belum terbukti';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat e
  WHERE(e.perusahaan_id,e.aset_id)=(t,asset)AND e.tanggal<day AND NOT lajur._bukti_jurnal_aset74(
   t,e.id,e.jurnal_id,e.permintaan_id,e.pengguna_id,e.tanggal,'SUSUT','catat',NULL,
   jsonb_build_array(jsonb_build_object('account',e.snapshot->'binding'->'profil'->>'akun_beban','debit_minor',e.jumlah::text,'credit_minor','0'),
    jsonb_build_object('account',e.snapshot->'binding'->'profil'->>'akun_akumulasi','debit_minor','0','credit_minor',e.jumlah::text))))
 OR EXISTS(SELECT FROM lajur.koreksi_susut_kandidat c LEFT JOIN lajur.entry_susut_kandidat e
  ON(e.perusahaan_id,e.aset_id,e.id)=(c.perusahaan_id,c.aset_id,c.asal_id)
  WHERE(c.perusahaan_id,c.aset_id)=(t,asset)AND c.tanggal<day
  AND(e.id IS NULL OR c.tanggal IS DISTINCT FROM e.tanggal OR c.jumlah<>e.jumlah OR c.snapshot->'entry'IS DISTINCT FROM to_jsonb(e)
   OR NOT lajur._bukti_jurnal_aset74(t,c.id,c.jurnal_id,c.permintaan_id,c.pengguna_id,c.tanggal,'SUSUT','balik',e.jurnal_id,
    jsonb_build_array(jsonb_build_object('account',e.snapshot->'binding'->'profil'->>'akun_akumulasi','debit_minor',c.jumlah::text,'credit_minor','0'),
     jsonb_build_object('account',e.snapshot->'binding'->'profil'->>'akun_beban','debit_minor','0','credit_minor',c.jumlah::text)))))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jejak jurnal penyusutan atau pembalik unit tidak utuh';END IF;
 SELECT * INTO plan FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,asset);
 SELECT id,(payload->'data'->>'efektif')::date INTO stop_id,cutoff FROM lajur.audit_rencana_susut_kandidat
 WHERE(perusahaan_id,aset_id,aksi)=(t,asset,'hentikan');
 IF cutoff>day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen yang ada bertanggal setelah retur; tanggal tidak diubah otomatis';END IF;
 IF plan.id IS NOT NULL THEN
  IF stop_id IS NULL AND plan.tanggal_mulai>day THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur mendahului rencana penyusutan; tanggal rencana tidak digeser otomatis';END IF;
  -- A missed due period must not become a backdated expense after disposal.
  -- Zero rounded installments carry no expense; existing entries remain facts,
  -- including reversals already proven above. No catch-up is posted here.
  IF EXISTS(SELECT FROM generate_series(1,(plan.konfigurasi->>'umur_bulan')::integer)n
   CROSS JOIN LATERAL(SELECT lajur.tanggal_susut63(plan.tanggal_mulai,n)due)scheduled
   WHERE scheduled.due<day AND(cutoff IS NULL OR scheduled.due<cutoff)
    AND round((plan.basis-(plan.konfigurasi->>'residu')::bigint)::numeric*n/(plan.konfigurasi->>'umur_bulan')::integer)
      >round((plan.basis-(plan.konfigurasi->>'residu')::bigint)::numeric*(n-1)/(plan.konfigurasi->>'umur_bulan')::integer)
    AND NOT EXISTS(SELECT FROM lajur.entry_susut_kandidat entry
     WHERE(entry.perusahaan_id,entry.aset_id,entry.periode)=(t,asset,date_trunc('month',scheduled.due)::date)))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada penyusutan jatuh tempo sebelum retur yang belum dibukukan; selesaikan melalui jadwal asal dahulu';END IF;
 END IF;
 SELECT coalesce(jsonb_agg(x ORDER BY x->>'kind',x->>'id'),'[]')INTO history FROM(
  SELECT jsonb_build_object('kind','entry','id',id,'date',tanggal,'amount',jumlah,'journal',jurnal_id)x
   FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,asset)
  UNION ALL SELECT jsonb_build_object('kind','inverse','id',id,'date',tanggal,'amount',jumlah,'journal',jurnal_id,'source',asal_id)
   FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,asset))events;
 RETURN jsonb_build_object('asset_id',asset,'acquisition_id',acquisition,'recognition_child_id',source.id,
  'date',day,'cost_minor',cost::text,'accumulated_minor',(depreciation-reversed)::bigint::text,
  'carrying_minor',(cost-depreciation+reversed)::bigint::text,'asset_account',item->>'asset_account',
  'accumulation_account',accumulation_account,'plan_id',plan.id,'existing_stop_id',stop_id,'existing_stop_on',cutoff,
  'stop_required',plan.id IS NOT NULL AND stop_id IS NULL,'history_fingerprint',encode(sha256(convert_to(history::text,'UTF8')),'hex'));
END $book74$;
REVOKE ALL ON FUNCTION lajur._nilai_buku_retur_aset74(uuid,jsonb,date)FROM PUBLIC;
