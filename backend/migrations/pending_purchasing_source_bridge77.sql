-- Unregistered read-only source contract. No journal/data writer or migration marker.
-- Existing human principal/tenant guards only; no raw-table or System grant.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.baca_sumber_pengadaan77(p_kind text,p_id uuid,p_event uuid,p_revision integer)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.peristiwa_pembelian_aset65%ROWTYPE;d lajur.dokumen_pembelian65%ROWTYPE;
 v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;
 h lajur.pembelian_barang_stok%ROWTYPE;reg lajur.tagihan_pembelian65%ROWTYPE;iv lajur.versi_penyelesaian69%ROWTYPE;
 pool record;src record;paid record;valid boolean;units jsonb;purpose text;supplier uuid;ref_kind text;event_id uuid;rev integer;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_kind IS NULL OR p_revision IS NULL OR p_id IS NULL OR p_event IS NULL OR p_revision NOT BETWEEN 1 AND 1000000 OR p_kind NOT IN('advance','invoice','handover')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis dan versi sumber harus eksplisit';END IF;
 IF p_kind='advance'THEN
  SELECT *INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id,jenis)=(t,p_id,p_event,'dp');
  SELECT *INTO STRICT d FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_id);
  SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
  purpose:=lajur._tujuan_dokumen_pengadaan67(t,p_id);
  IF purpose='stok'THEN PERFORM 1 FROM lajur._konteks_pemesanan44();ELSE PERFORM 1 FROM lajur._konteks_nonstok_kandidat();END IF;
  IF(v.revisi,v.status)IS DISTINCT FROM(p_revision,'disetujui'::text)OR e.jurnal_id IS NULL
  OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,e.jurnal_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP belum dibayar atau berubah';END IF;
  SELECT *INTO STRICT pool FROM lajur._sisa_dp_event70(t,e.id);
  valid:=true;
  BEGIN PERFORM lajur._validasi_dp_pembelian77(t,e.snapshot->>'debit');
  EXCEPTION WHEN invalid_parameter_value THEN valid:=false;END;
  RETURN jsonb_build_object('kind',CASE WHEN EXISTS(SELECT FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,posting_event,jenis)=(t,e.id,'advance'))THEN'paid_advance70'ELSE'paid_advance65'END,
   'company_id',t,'actor_id',a,'document_id',d.id,'event_id',e.id,'revision',v.revisi,'supplier_id',v.pemasok_id,
   'date',e.tanggal,'currency','IDR','posted',true,'current',true,'remaining_minor',pool.sisa::text,
   'advance_account',e.snapshot->>'debit','accounts_valid',valid,'real_order_id',CASE WHEN d.jenis='pesanan'THEN d.id END);
 ELSIF p_kind='invoice'THEN
  SELECT *INTO STRICT reg FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(t,p_id);
  SELECT *INTO STRICT src FROM lajur._sumber_tagihan_pembelian65(t,p_id);
  IF reg.jenis='stok'THEN
   PERFORM 1 FROM lajur._konteks_pemesanan44();
   SELECT *INTO STRICT h FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,reg.stok_id);
   supplier:=h.pemasok_id;event_id:=h.id;rev:=h.versi;ref_kind:='invoice_stock26';
  ELSIF reg.jenis='aset'THEN
   PERFORM 1 FROM lajur._konteks_nonstok_kandidat();
   SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,reg.aset_dokumen_id)ORDER BY revisi DESC LIMIT 1;
   SELECT *INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 z WHERE(z.perusahaan_id,z.dokumen_id,z.jenis)=(t,reg.aset_dokumen_id,'akui')
    AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(t,z.id));
   supplier:=v.pemasok_id;event_id:=e.id;rev:=v.revisi;ref_kind:='invoice_asset65';
  ELSIF reg.jenis='penerimaan'THEN
   PERFORM 1 FROM lajur._konteks_pemesanan44();
   SELECT *INTO STRICT iv FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
   SELECT pemasok_id INTO STRICT supplier FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,p_id);
   event_id:=iv.id;rev:=iv.revisi;ref_kind:='invoice_receipt69';
  ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber tagihan belum didukung';END IF;
  IF(event_id,rev)IS DISTINCT FROM(p_event,p_revision)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi tagihan berubah';END IF;
  SELECT *INTO STRICT paid FROM lajur._saldo_pembayaran_pembelian65(t,p_id);
  IF paid.dibayar<0 OR src.alokasi_dp<0 OR paid.dibayar+src.alokasi_dp>src.total THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo tagihan tidak dapat direkonsiliasi';END IF;
  RETURN jsonb_build_object('kind',ref_kind,'company_id',t,'actor_id',a,'document_id',p_id,'event_id',event_id,'revision',rev,
   'supplier_id',supplier,'date',src.tanggal,'currency','IDR','current',true,'posted',true,
   'gross_minor',src.total::text,'remaining_minor',(src.total-paid.dibayar-src.alokasi_dp)::bigint::text,
   'payable_account',src.akun_utang,'accounts_valid',lajur.akun_biaya_terutang_sesuai(t,src.akun_utang,'utang'),
   'order_id',CASE WHEN reg.jenis='penerimaan'THEN(SELECT pesanan_id FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,(SELECT penerimaan_id FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,p_id))))END);
 END IF;
 PERFORM 1 FROM lajur._konteks_nonstok_kandidat();
 SELECT *INTO STRICT d FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_id);
 SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
 SELECT *INTO STRICT r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
 IF lajur._tujuan_dokumen_pengadaan67(t,p_id)IS DISTINCT FROM'aset'
 OR(r.id,r.revisi,r.status,r.versi_dokumen,v.status)IS DISTINCT FROM(p_event,p_revision,'diterima'::text,v.id,'disetujui'::text)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Serah terima aset bukan sumber aktif yang sama';END IF;
 SELECT jsonb_agg(jsonb_build_object('unit_id',u.id,'line_id',u.item_id,'quantity',u.jumlah::text,
  'commercial_line_minor',i.jumlah_minor::text,'line_quantity',i.jumlah::text,
  'asset_id',coalesce(x.aset_id,md5('lajur/pembelian65/asset/'||t::text||'/'||p_id::text||'/'||u.id::text)::uuid),
  'recognized',x.aset_id IS NOT NULL)ORDER BY u.id)INTO units
 FROM lajur.unit_penerimaan_pembelian65 u
 JOIN lajur.item_dokumen_pembelian65 i ON(i.perusahaan_id,i.dokumen_id,i.revisi,i.id)=(u.perusahaan_id,u.dokumen_id,u.revisi_dokumen,u.item_id)
 LEFT JOIN lajur.identitas_unit_pembelian65 x ON(x.perusahaan_id,x.dokumen_id,x.unit_id)=(u.perusahaan_id,u.dokumen_id,u.id)
 WHERE(u.perusahaan_id,u.dokumen_id,u.revisi)=(t,p_id,r.revisi);
 IF units IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Unit serah terima tidak tersedia';END IF;
 RETURN jsonb_build_object('kind','asset_handover65','company_id',t,'actor_id',a,'document_id',p_id,'event_id',r.id,'revision',r.revisi,
  'document_version_id',v.id,'supplier_id',v.pemasok_id,'date',r.tanggal_penguasaan,'currency','IDR','current',true,'control_verified',true,'units',units,
  'invoice_present',EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 WHERE(perusahaan_id,dokumen_id)=(t,p_id)),
  'tax_scope','requires_explicit_binding','valuation_port_required',true,'activates_depreciation',false);
END $$;
ALTER FUNCTION lajur.baca_sumber_pengadaan77(text,uuid,uuid,integer)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.baca_sumber_pengadaan77(text,uuid,uuid,integer)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_sumber_pengadaan77(text,uuid,uuid,integer)TO lajur_pilot_a,lajur_pilot_b;
