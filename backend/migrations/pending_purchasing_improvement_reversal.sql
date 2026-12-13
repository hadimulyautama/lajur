-- PRIVATE reversal adapter for the SAME Purchasing source event. No refund,
-- rewritten history, new asset or duplicate liability/payment is introduced.
CREATE TABLE lajur.pembalik_perbaikan_pembelian(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,alokasi_id uuid NOT NULL,peristiwa_id uuid NOT NULL,
 tanggal date NOT NULL CHECK(isfinite(tanggal)),permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 jurnal_id uuid NOT NULL,payload jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,alokasi_id),UNIQUE(perusahaan_id,permintaan_id),CHECK(id=jurnal_id AND id<>permintaan_id),
 FOREIGN KEY(perusahaan_id,alokasi_id)REFERENCES lajur.alokasi_perbaikan_pembelian(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)DEFERRABLE INITIALLY DEFERRED
);
ALTER TABLE lajur.pembalik_perbaikan_pembelian ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembalik_perbaikan_pembelian FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.pembalik_perbaikan_pembelian USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pembalik_perbaikan_pembelian FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.pembalik_perbaikan_pembelian FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._bukti_pembalik_perbaikan65(t uuid,p_id uuid,p_number boolean DEFAULT false)RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(bool_and(j.id IS NOT NULL AND audit.jurnal_id IS NOT NULL AND r.id=r.jurnal_id AND r.tanggal=a.tanggal
 AND(j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,j.tanggal)=(r.permintaan_id,r.pengguna_id,r.id,1,r.tanggal)
 AND req.payload=r.payload AND(req.hasil_id,req.jalur)=(r.id,'nonstok')
 AND r.payload->>'module'='purchasing65/improvement-reversal'
 AND(r.payload->>'source',r.payload->>'owner_event',r.payload->>'event',r.payload->>'document')=(a.id::text,r.peristiwa_id::text,r.id::text,a.dokumen_id::text)
 AND owner_event.jenis='balik'AND owner_event.asal_id=a.peristiwa_id AND owner_event.dokumen_id=a.dokumen_id
 AND owner_event.pengguna_id=r.pengguna_id AND owner_event.tanggal=r.tanggal
 AND r.payload->>'server_snapshot_sha256'=encode(sha256(convert_to(owner_event.snapshot::text,'UTF8')),'hex')
 AND(source.f->'source_valid')='true'::jsonb
 AND(SELECT count(*)=CASE WHEN a.ppn_masukan=0 THEN 2 ELSE 3 END AND sum(b.debit)=a.bruto AND sum(b.kredit)=a.bruto
   AND count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(a.akun_utang,a.bruto,0))=1
   AND count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(a.akun_modal,0,a.jumlah_modal))=1
   AND(a.ppn_masukan=0 OR count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(a.akun_pajak,0,a.ppn_masukan))=1)
   FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,r.id))
 AND(NOT p_number OR EXISTS(SELECT FROM lajur.nomor_jurnal37 n WHERE(n.perusahaan_id,n.jurnal_id,n.mesin,n.peristiwa_id,n.kaki,n.asal_jurnal)=(t,r.id,'AT',r.id,'balik',a.jurnal_id)))),false)
 FROM lajur.pembalik_perbaikan_pembelian r JOIN lajur.alokasi_perbaikan_pembelian a ON(a.perusahaan_id,a.id)=(r.perusahaan_id,r.alokasi_id)
 JOIN lajur.peristiwa_pembelian_aset65 owner_event ON(owner_event.perusahaan_id,owner_event.id)=(r.perusahaan_id,r.peristiwa_id)
 LEFT JOIN LATERAL(SELECT f FROM lajur._fakta_perbaikan_pembelian(t,a.aset_id,a.jurnal_id,a.baris_jurnal,a.peristiwa_id,ARRAY[a.id])f)source ON true
 LEFT JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(r.perusahaan_id,r.id)
 LEFT JOIN lajur.audit_posting audit ON(audit.perusahaan_id,audit.jurnal_id,audit.pengguna_id)=(r.perusahaan_id,r.id,r.pengguna_id)
 LEFT JOIN lajur.request_aset_kandidat req ON(req.perusahaan_id,req.permintaan_id,req.pengguna_id)=(r.perusahaan_id,r.permintaan_id,r.pengguna_id)
 WHERE(r.perusahaan_id,r.id)=(t,p_id)AND t=(SELECT k.perusahaan_id FROM lajur._konteks_susut63(NULL)k)
$$;
REVOKE ALL ON FUNCTION lajur._bukti_pembalik_perbaikan65(uuid,uuid,boolean)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._balik_perbaikan_pembelian65(p_doc uuid,p_owner_event uuid,p_event uuid,p_key uuid,p_allocation uuid,p_snapshot jsonb)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;x lajur.alokasi_perbaikan_pembelian%ROWTYPE;payload jsonb;lines jsonb;fresh boolean;known lajur.pembalik_perbaikan_pembelian%ROWTYPE;s jsonb;
BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF p_doc IS NULL OR p_owner_event IS NULL OR p_event IS NULL OR p_key IS NULL OR p_allocation IS NULL
 OR p_key=ANY(ARRAY[p_doc,p_owner_event,p_event,p_allocation])OR jsonb_typeof(p_snapshot)IS DISTINCT FROM'object'
 OR(p_snapshot->>'perusahaan',p_snapshot->>'aktor',p_snapshot->>'dokumen',p_snapshot->>'event',p_snapshot->>'aksi')IS DISTINCT FROM(t::text,a::text,p_doc::text,p_owner_event::text,'balik')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti server pembalik perbaikan tidak sesuai';END IF;
 SELECT *INTO STRICT x FROM lajur.alokasi_perbaikan_pembelian src WHERE(src.perusahaan_id,src.dokumen_id,src.id)=(t,p_doc,p_allocation)
 AND src.peristiwa_id=(p_snapshot->>'asal')::uuid;
 payload:=jsonb_build_object('module','purchasing65/improvement-reversal','document',p_doc,'owner_event',p_owner_event,'event',p_event,'source',x.id,
 'server_snapshot_sha256',encode(sha256(convert_to(p_snapshot::text,'UTF8')),'hex'));
 fresh:=lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 SELECT *INTO known FROM lajur.pembalik_perbaikan_pembelian r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key);
 IF NOT fresh THEN
  IF(known.id,known.alokasi_id,known.peristiwa_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,x.id,p_owner_event,a,payload)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pembalik sudah dipakai sumber berbeda';END IF;
  RETURN;
 END IF;
 PERFORM lajur._kunci_shared_penyesuaian_aset(x.aset_id,p_key,jsonb_build_object('aksi','source_reversal','aset',x.aset_id,'data',payload),'manusia');
 IF EXISTS(SELECT FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.jurnal_sumber,c.baris_sumber)=(t,x.jurnal_id,x.baris_jurnal))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber telah diadopsi ke nilai aset; koreksi penyesuaian terkait sebelum membalik Pembelian';END IF;
 IF EXISTS(SELECT FROM lajur.pembalik_perbaikan_pembelian r WHERE(r.perusahaan_id,r.alokasi_id)=(t,x.id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber perbaikan sudah dibalik';END IF;
 s:=lajur._sumber_buku_penyesuaian_aset(x.aset_id,x.jurnal_id,x.baris_jurnal);
 IF(s->>'date')::date IS DISTINCT FROM x.tanggal OR(p_snapshot->>'tanggal')::date IS DISTINCT FROM x.tanggal THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pembalik harus tetap tanggal sumber';END IF;
 IF(SELECT count(*)=1 AND bool_and(p.terbuka)FROM lajur.periode p WHERE p.perusahaan_id=t AND x.tanggal BETWEEN p.awal AND p.akhir)IS NOT TRUE THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode tanggal sumber tertutup; tanggal tidak digeser';END IF;
 lines:=jsonb_build_array(jsonb_build_object('akun',x.akun_modal,'debit',0,'kredit',x.jumlah_modal));
 IF x.ppn_masukan>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('akun',x.akun_pajak,'debit',0,'kredit',x.ppn_masukan));END IF;
 lines:=lines||jsonb_build_array(jsonb_build_object('akun',x.akun_utang,'debit',x.bruto,'kredit',0));
 INSERT INTO lajur.pembalik_perbaikan_pembelian(perusahaan_id,id,alokasi_id,peristiwa_id,tanggal,permintaan_id,pengguna_id,jurnal_id,payload)
 VALUES(t,p_event,x.id,p_owner_event,x.tanggal,p_key,a,p_event,payload);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Pembalik perbaikan dari Pembelian '||p_doc::text,lines);
 IF lajur.posting_draf(p_event,1,x.tanggal,p_key)IS DISTINCT FROM p_event THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas jurnal pembalik berbeda';END IF;
 -- The existing typed global finalizer checks header/audit/GL here. Owner-event
 -- lineage and numbering are proved after the parent writer inserts its event.
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
END $$;
REVOKE ALL ON FUNCTION lajur._balik_perbaikan_pembelian65(uuid,uuid,uuid,uuid,uuid,jsonb)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._selesai_pembalik_perbaikan65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 PERFORM lajur._alokasi_nomor_jurnal37(NEW.perusahaan_id,NEW.id,false);
 IF lajur._bukti_pembalik_perbaikan65(NEW.perusahaan_id,NEW.id,true)IS NOT TRUE THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik perbaikan tanpa sumber, jurnal, nomor dan audit kanonis yang sah';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._selesai_pembalik_perbaikan65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER perbaikan_pembelian_pembalik_selesai AFTER INSERT ON lajur.pembalik_perbaikan_pembelian
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._selesai_pembalik_perbaikan65();

-- Same private source resolver; a reverse is AT/balik linked to its original.
CREATE OR REPLACE FUNCTION lajur._sumber_jurnal_perbaikan_pembelian(t uuid,p_journal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE x jsonb;r record;BEGIN
 FOR x IN SELECT value FROM lajur._fakta_perbaikan_pembelian(t,NULL,p_journal,NULL)value LOOP
  IF x->'source_valid'IS DISTINCT FROM'true'::jsonb THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber perbaikan tanpa provenance kanonis';END IF;
  RETURN QUERY SELECT'AT'::text,(x->'source_identity'->>'allocation_id')::uuid,'catat'::text,NULL::uuid;
 END LOOP;
 FOR r IN SELECT rev.id,source.jurnal_id FROM lajur.pembalik_perbaikan_pembelian rev
 JOIN lajur.alokasi_perbaikan_pembelian source ON(source.perusahaan_id,source.id)=(rev.perusahaan_id,rev.alokasi_id)
 WHERE(rev.perusahaan_id,rev.id)=(t,p_journal)LOOP
  IF lajur._bukti_pembalik_perbaikan65(t,r.id,false)IS NOT TRUE THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembalik perbaikan tanpa provenance kanonis';END IF;
  RETURN QUERY SELECT'AT'::text,r.id,'balik'::text,r.jurnal_id;
 END LOOP;
END $$;
