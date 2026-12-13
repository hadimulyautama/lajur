-- PRIVATE Purchasing-owned source facts for existing-asset improvements.
-- No public grants, accounting policy defaults, shadow unit/register or journal
-- writer here. Canonical Purchasing adapter alone produces these immutable rows.
CREATE TABLE lajur.tujuan_perbaikan_pembelian(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi_dokumen integer NOT NULL,versi_dokumen uuid NOT NULL,item_id uuid NOT NULL,
 aset_id uuid NOT NULL,jenis_sumber text NOT NULL CHECK(jenis_sumber IN('kapitalisasi_sumber','reklas_dari_pengerjaan')),
 referensi_kebijakan text NOT NULL CHECK(length(btrim(referensi_kebijakan))BETWEEN 1 AND 240),
 siap_pada date CHECK(siap_pada IS NULL OR isfinite(siap_pada)),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi_dokumen,item_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,item_id)REFERENCES lajur.item_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id)
);
CREATE TABLE lajur.alokasi_perbaikan_pembelian(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi_dokumen integer NOT NULL,versi_dokumen uuid NOT NULL,
 peristiwa_id uuid NOT NULL,item_id uuid NOT NULL,revisi_penerimaan integer NOT NULL,baris_penerimaan uuid NOT NULL,
 aset_id uuid NOT NULL,jenis_sumber text NOT NULL CHECK(jenis_sumber IN('kapitalisasi_sumber','reklas_dari_pengerjaan')),
 tanggal date NOT NULL CHECK(isfinite(tanggal)),jurnal_id uuid NOT NULL,baris_jurnal integer NOT NULL CHECK(baris_jurnal BETWEEN 1 AND 10000),
 jumlah_modal bigint NOT NULL CHECK(jumlah_modal BETWEEN 1 AND 100000000000000),
 bruto bigint NOT NULL CHECK(bruto BETWEEN jumlah_modal AND 100000000000000),
 ppn_masukan bigint NOT NULL CHECK(ppn_masukan>=0 AND bruto=jumlah_modal+ppn_masukan),
 akun_modal text NOT NULL,akun_utang text NOT NULL,akun_pajak text,
 basis_produsen jsonb NOT NULL CHECK(jsonb_typeof(basis_produsen)='object'AND pg_column_size(basis_produsen)<=65536),
 referensi_kebijakan text NOT NULL CHECK(length(btrim(referensi_kebijakan))BETWEEN 1 AND 240),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,jurnal_id,baris_jurnal),
 UNIQUE(perusahaan_id,peristiwa_id,baris_penerimaan),UNIQUE(perusahaan_id,permintaan_id),
 CHECK(id=jurnal_id),CHECK(id<>permintaan_id),CHECK(akun_modal<>akun_utang),
 CHECK((ppn_masukan=0 AND akun_pajak IS NULL)OR(ppn_masukan>0 AND akun_pajak IS NOT NULL AND akun_pajak<>akun_modal AND akun_pajak<>akun_utang)),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,item_id)REFERENCES lajur.tujuan_perbaikan_pembelian(perusahaan_id,dokumen_id,revisi_dokumen,item_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_penerimaan,baris_penerimaan)REFERENCES lajur.unit_penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(jurnal_id,baris_jurnal)REFERENCES lajur.baris_jurnal(jurnal_id,urutan)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,akun_modal)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_pajak)REFERENCES lajur.rekening(perusahaan_id,kode)
);
-- Readiness is a separate append-only fact. No pause/unready toggle and no
-- mutation of the financial/source/tax fingerprint when readiness is recorded.
CREATE TABLE lajur.kesiapan_perbaikan_pembelian(
 perusahaan_id uuid NOT NULL,alokasi_id uuid NOT NULL,id uuid NOT NULL,siap_pada date NOT NULL CHECK(isfinite(siap_pada)),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 referensi text NOT NULL CHECK(length(btrim(referensi))BETWEEN 1 AND 240),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,alokasi_id),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,alokasi_id)REFERENCES lajur.alokasi_perbaikan_pembelian(perusahaan_id,id)
);
DO $source_tables$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['tujuan_perbaikan_pembelian','alokasi_perbaikan_pembelian','kesiapan_perbaikan_pembelian']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
 END LOOP;
END $source_tables$;

CREATE FUNCTION lajur._fakta_perbaikan_pembelian(t uuid,p_asset uuid,p_journal uuid DEFAULT NULL,p_line integer DEFAULT NULL,p_event uuid DEFAULT NULL,p_allocations uuid[] DEFAULT NULL)RETURNS SETOF jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH candidates AS(
 SELECT a.*,e.jenis owner_kind,e.dokumen_id owner_doc,e.pengguna_id owner_actor,e.snapshot,
 v.id actual_version,v.revisi actual_revision,v.status version_status,
 target.aset_id target_asset,target.jenis_sumber target_kind,target.referensi_kebijakan target_policy,
 u.item_id receipt_item,u.versi_dokumen receipt_version,
 j.tanggal journal_day,j.permintaan_id journal_request,j.diposting_oleh journal_actor,j.draf_id,j.revisi_draf,
 b.akun line_account,b.debit line_debit,b.kredit line_credit,
 n.mesin,n.peristiwa_id number_event,n.kaki,n.asal_jurnal,
 ready.id readiness_id,ready.siap_pada,
 EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,e.id)) reversed,
 EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,a.jurnal_id,a.pengguna_id)) audit_valid,
 (SELECT count(*)=CASE WHEN a.ppn_masukan=0 THEN 2 ELSE 3 END
  AND sum(x.debit)=sum(x.kredit)AND sum(x.debit)=a.bruto
  AND count(*)FILTER(WHERE(x.akun,x.debit,x.kredit)=(a.akun_modal,a.jumlah_modal,0))=1
  AND count(*)FILTER(WHERE(x.akun,x.debit,x.kredit)=(a.akun_utang,0,a.bruto))=1
  AND(a.ppn_masukan=0 OR count(*)FILTER(WHERE(x.akun,x.debit,x.kredit)=(a.akun_pajak,a.ppn_masukan,0))=1)
  FROM lajur.baris_jurnal x WHERE(x.perusahaan_id,x.jurnal_id)=(t,a.jurnal_id)) lines_valid,
 (SELECT coalesce(sum(c.jumlah),0)FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c
  WHERE(c.perusahaan_id,c.aset_id,c.jurnal_sumber,c.baris_sumber)=(t,a.aset_id,a.jurnal_id,a.baris_jurnal)
  AND c.bukti->'source_identity'->>'allocation_id'=a.id::text) used
 FROM lajur.alokasi_perbaikan_pembelian a
 JOIN lajur.peristiwa_pembelian_aset65 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)
 JOIN lajur.versi_dokumen_pembelian65 v ON(v.perusahaan_id,v.dokumen_id,v.revisi,v.id)=(a.perusahaan_id,a.dokumen_id,a.revisi_dokumen,a.versi_dokumen)
 JOIN lajur.tujuan_perbaikan_pembelian target ON(target.perusahaan_id,target.dokumen_id,target.revisi_dokumen,target.item_id)=(a.perusahaan_id,a.dokumen_id,a.revisi_dokumen,a.item_id)
 JOIN lajur.unit_penerimaan_pembelian65 u ON(u.perusahaan_id,u.dokumen_id,u.revisi,u.id)=(a.perusahaan_id,a.dokumen_id,a.revisi_penerimaan,a.baris_penerimaan)
 LEFT JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(a.perusahaan_id,a.jurnal_id)
 LEFT JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id,b.urutan)=(a.perusahaan_id,a.jurnal_id,a.baris_jurnal)
 LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(a.perusahaan_id,a.jurnal_id)
 LEFT JOIN lajur.kesiapan_perbaikan_pembelian ready ON(ready.perusahaan_id,ready.alokasi_id)=(a.perusahaan_id,a.id)
 WHERE a.perusahaan_id=t AND(p_asset IS NULL OR a.aset_id=p_asset)
 AND(p_journal IS NULL OR a.jurnal_id=p_journal)AND(p_line IS NULL OR a.baris_jurnal=p_line)AND(p_event IS NULL OR a.peristiwa_id=p_event)AND(p_allocations IS NULL OR a.id=ANY(p_allocations))
 AND t=(SELECT k.perusahaan_id FROM lajur._konteks_susut63(NULL)k)
 ), verified AS(
 SELECT x.*,coalesce(owner_kind='akui'AND owner_doc=dokumen_id AND owner_actor=pengguna_id
  AND version_status='disetujui'AND(target_asset,target_kind,target_policy)=(aset_id,jenis_sumber,referensi_kebijakan)
  AND(receipt_item,receipt_version)=(item_id,versi_dokumen)
  AND(snapshot->>'versi_dokumen',snapshot->>'event')=(versi_dokumen::text,peristiwa_id::text)
  AND EXISTS(SELECT FROM jsonb_array_elements(snapshot->'basis_unit')basis WHERE basis=basis_produsen)
  AND(basis_produsen->>'unit',basis_produsen->>'item',basis_produsen->>'basis',basis_produsen->>'akun_aset',basis_produsen->>'akun_utang')
   =(baris_penerimaan::text,item_id::text,jumlah_modal::text,akun_modal,akun_utang)
  AND CASE WHEN snapshot->>'kontrak_ppn'='66' THEN
    (basis_produsen->>'bruto',basis_produsen->>'ppn_masukan')=(bruto::text,ppn_masukan::text)
    AND(akun_pajak IS NULL OR basis_produsen->>'akun_pajak'=akun_pajak)
    AND basis_produsen?&ARRAY['neto','ppn','data_pajak','mode_pajak','kredit_ppn']
   ELSE snapshot->'data'->>'scope_pajak'='tanpa_ppn_biaya_bunga'AND ppn_masukan=0 AND bruto=jumlah_modal END
  AND(journal_day,journal_request,journal_actor,draf_id,revisi_draf)=(tanggal,permintaan_id,pengguna_id,id,1)
  AND(line_account,line_debit,line_credit)=(akun_modal,jumlah_modal,0)
  AND audit_valid AND lines_valid
  AND EXISTS(SELECT FROM lajur.request_aset_kandidat req WHERE(req.perusahaan_id,req.permintaan_id,req.pengguna_id,req.hasil_id,req.jalur)=(x.perusahaan_id,x.permintaan_id,x.pengguna_id,x.id,'nonstok')
   AND req.payload->>'module'='purchasing65/improvement'AND req.payload->'basis'=x.basis_produsen
   AND req.payload->>'server_snapshot_sha256'=encode(sha256(convert_to(x.snapshot::text,'UTF8')),'hex')),false) source_valid,
  encode(sha256(convert_to(jsonb_build_array(perusahaan_id,id,aset_id,dokumen_id,versi_dokumen,revisi_dokumen,peristiwa_id,item_id,baris_penerimaan,jurnal_id,baris_jurnal,tanggal,jumlah_modal,bruto,ppn_masukan,akun_modal,akun_utang,akun_pajak,jenis_sumber,referensi_kebijakan,basis_produsen)::text,'UTF8')),'hex') financial_fp,
  encode(sha256(convert_to(jsonb_build_array(perusahaan_id,peristiwa_id,basis_produsen,snapshot->'kontrak_ppn',snapshot->'data'->'scope_pajak')::text,'UTF8')),'hex') tax_fp
 FROM candidates x
 )SELECT jsonb_build_object('company',t,'journal',jurnal_id,'line',baris_jurnal,'date',tanggal,
 'account',akun_modal,'kind',jenis_sumber,'scope',CASE WHEN jenis_sumber='reklas_dari_pengerjaan'THEN'pengerjaan_disetujui'ELSE'kapitalisasi_pembelian'END,
 'policy_reference',referensi_kebijakan,'proof',financial_fp,'ceiling_minor',jumlah_modal,'used_minor',used,
 'approved',source_valid AND(mesin,number_event,kaki)=('AT',id,'catat')AND asal_jurnal IS NULL AND NOT reversed AND readiness_id IS NOT NULL AND siap_pada<=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date,
 'source_valid',source_valid,'financial_valid',source_valid AND(mesin,number_event,kaki)=('AT',id,'catat')AND asal_jurnal IS NULL,'active',NOT reversed,'ready',siap_pada,'readiness_id',readiness_id,
 'source_identity',jsonb_build_object('company_id',t,'parent_id',aset_id,'journal_id',jurnal_id,'line',baris_jurnal,
  'source_module','purchasing65','scope',CASE WHEN jenis_sumber='kapitalisasi_sumber'THEN'asset_capitalization'ELSE'approved_capital_reclass'END,
  'target_kind','existing_asset_improvement','document_id',dokumen_id,'version_id',versi_dokumen,'event_id',peristiwa_id,'owner_line_id',item_id,
  'receipt_row_id',baris_penerimaan,'unit_id',NULL,'allocation_id',id,'revision',revisi_dokumen,'source_fingerprint',financial_fp,'tax_fingerprint',tax_fp))
 FROM verified
$$;

CREATE FUNCTION lajur._sumber_buku_penyesuaian_aset(p_asset uuid,p_journal uuid,p_line integer)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s jsonb;n integer;BEGIN
 SELECT k.perusahaan_id INTO STRICT t FROM lajur._konteks_susut63(NULL)k;
 IF p_asset IS NULL OR p_journal IS NULL OR p_line IS NULL OR p_line NOT BETWEEN 1 AND 10000 THEN RAISE NO_DATA_FOUND;END IF;
 SELECT count(*),(jsonb_agg(x))->0 INTO n,s FROM lajur._fakta_perbaikan_pembelian(t,p_asset,p_journal,p_line)x;
 IF n<>1 OR(s->>'used_minor')::numeric>(s->>'ceiling_minor')::numeric OR s->'financial_valid'IS DISTINCT FROM'true'::jsonb OR s->'active'IS DISTINCT FROM'true'::jsonb THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber alokasi Pembelian tidak ada, ambigu, berubah atau sudah dibalik';END IF;
 RETURN s;
END $$;

CREATE FUNCTION lajur._pilihan_buku_penyesuaian_aset(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;answer jsonb;BEGIN
 SELECT k.perusahaan_id INTO STRICT t FROM lajur._konteks_susut63('manusia')k;
 IF NOT EXISTS(SELECT FROM lajur.aset_register a WHERE(a.perusahaan_id,a.id)=(t,p_asset))THEN RAISE NO_DATA_FOUND;END IF;
 WITH facts AS MATERIALIZED(SELECT x FROM lajur._fakta_perbaikan_pembelian(t,p_asset,NULL,NULL)x),
 choices AS(SELECT x FROM facts WHERE x->'approved'='true'::jsonb AND(x->>'ceiling_minor')::numeric>(x->>'used_minor')::numeric ORDER BY(x->>'date')::date DESC,x->>'journal',x->>'line'LIMIT 100),
 accounts AS(SELECT r.kode,r.nama FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.aktif AND r.kategori='beban'AND r.saldo_normal='debit'
  AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode)AND c.aktif)ORDER BY r.kode LIMIT 100)
 SELECT jsonb_build_object('sources',coalesce((SELECT jsonb_agg(jsonb_build_object('journal',x->'journal','line',x->'line','approved',x->'approved','value',(x->>'journal')||':'||(x->>'line'),'label','Pembelian '||(x->'source_identity'->>'document_id'),'available_minor',((x->>'ceiling_minor')::numeric-(x->>'used_minor')::numeric)::text,'source_identity',x->'source_identity')ORDER BY(x->>'date')::date DESC,x->>'journal',x->>'line')FROM choices),'[]'::jsonb),
  'loss_accounts',coalesce((SELECT jsonb_agg(jsonb_build_object('code',kode,'label',nama)ORDER BY kode)FROM accounts),'[]'::jsonb))INTO answer;
 RETURN answer;
END $$;

CREATE FUNCTION lajur._validasi_sumber_penyesuaian_aset(p_asset uuid,p_bindings jsonb)RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;n integer;valid integer;ids uuid[];BEGIN
 SELECT k.perusahaan_id INTO STRICT t FROM lajur._konteks_susut63(NULL)k;
 IF p_asset IS NULL OR jsonb_typeof(p_bindings)IS DISTINCT FROM'array'OR jsonb_array_length(p_bindings)NOT BETWEEN 1 AND 50 OR pg_column_size(p_bindings)>1048576 THEN RETURN false;END IF;
 n:=jsonb_array_length(p_bindings);
 SELECT array_agg(DISTINCT lajur._uuid_penyesuaian_aset(x->'source_identity'->>'allocation_id'))INTO ids FROM jsonb_array_elements(p_bindings)x;
 IF(SELECT count(DISTINCT jsonb_build_array(x->'source_identity'->>'allocation_id',x->>'claim_revision'))FROM jsonb_array_elements(p_bindings)x)<>n THEN RETURN false;END IF;
 WITH facts AS MATERIALIZED(SELECT x FROM lajur._fakta_perbaikan_pembelian(t,p_asset,NULL,NULL,NULL,ids)x),supplied AS(SELECT b FROM jsonb_array_elements(p_bindings)b)
 SELECT count(*)INTO valid FROM supplied s WHERE EXISTS(SELECT FROM facts f
 WHERE f.x->'financial_valid'='true'::jsonb AND f.x->'active'='true'::jsonb AND(f.x->>'used_minor')::numeric<=(f.x->>'ceiling_minor')::numeric
 AND f.x->'source_identity'=s.b->'source_identity'AND f.x->>'proof'=s.b->>'proof'
 AND(f.x->>'company',f.x->>'journal',f.x->>'line',f.x->>'kind',f.x->>'account')=(t::text,s.b->>'journal',s.b->>'line',s.b->>'kind',s.b->>'account')
 AND f.x->'readiness_id'IS NOT NULL AND f.x->'readiness_id'<>'null'::jsonb AND f.x->'readiness_id'=s.b->'readiness_id'
 AND CASE WHEN s.b?'claim_revision'THEN EXISTS(SELECT FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c
  WHERE(c.perusahaan_id,c.aset_id,c.revisi_id,c.jurnal_sumber,c.baris_sumber)=(t,p_asset,(s.b->>'claim_revision')::uuid,(s.b->>'journal')::uuid,(s.b->>'line')::integer)
  AND c.jumlah::text=s.b->>'claim_minor'AND c.bukti=s.b AND(c.jumlah<=((f.x->>'ceiling_minor')::numeric)))ELSE true END);
 RETURN valid=n;
END $$;

-- Curated pending facts used by reconciliation/Closing owner. WIP without a
-- readiness fact is distinguished from ready/capitalized cost awaiting adoption.
CREATE FUNCTION lajur._kewajiban_sumber_perbaikan(t uuid,p_start date,p_end date,p_today date)RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF p_start IS NULL OR p_end IS NULL OR p_today IS NULL OR NOT isfinite(p_start)OR NOT isfinite(p_end)OR NOT isfinite(p_today)
 OR p_start>p_end OR p_today>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Cutoff sumber Pembelian tidak sah';END IF;
 RETURN QUERY SELECT x||jsonb_build_object('pending_minor',greatest((x->>'ceiling_minor')::numeric-(x->>'used_minor')::numeric,0)::text,
 'requires_review',(x->>'used_minor')::numeric>(x->>'ceiling_minor')::numeric OR x->'financial_valid'IS DISTINCT FROM'true'::jsonb OR(x->'active'='false'::jsonb AND(x->>'used_minor')::numeric>0)
  OR(x->'active'='true'::jsonb AND(x->>'ceiling_minor')::numeric>(x->>'used_minor')::numeric
   AND(x->>'kind'='kapitalisasi_sumber'OR x->'readiness_id'<>'null'::jsonb)))
 FROM lajur._fakta_perbaikan_pembelian(t,NULL,NULL,NULL)x
 WHERE(x->>'date')::date<=least(p_end,p_today)AND(x->'active'='true'::jsonb OR(x->>'used_minor')::numeric>0)
;
END $$;
REVOKE ALL ON FUNCTION lajur._fakta_perbaikan_pembelian(uuid,uuid,uuid,integer,uuid,uuid[]),
lajur._sumber_buku_penyesuaian_aset(uuid,uuid,integer),lajur._pilihan_buku_penyesuaian_aset(uuid),
lajur._validasi_sumber_penyesuaian_aset(uuid,jsonb),lajur._kewajiban_sumber_perbaikan(uuid,date,date,date)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
