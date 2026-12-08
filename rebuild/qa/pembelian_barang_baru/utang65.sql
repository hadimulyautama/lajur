-- AP is projected from the canonical journal legs, never copied unit liabilities.
CREATE FUNCTION lajur.posisi_utang_aset65(p_cutoff date)
RETURNS TABLE(modul text,id uuid,item integer,pemasok_id uuid,nama_pemasok text,tanggal date,jatuh_tempo date,nomor text,jumlah numeric,dibayar numeric,sisa numeric,akun_utang text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF p_cutoff IS NULL OR NOT isfinite(p_cutoff)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal laporan tidak sah';END IF;
 RETURN QUERY WITH roots AS(
  SELECT 'aset'::text module,d.id root,v.pemasok_id supplier,v.snapshot->'pemasok'->>'nama' supplier_name,
   d.nomor||' · '||i.nomor number FROM lajur.dokumen_pembelian65 d
   JOIN lajur.invoice_pembelian_aset65 i ON(i.perusahaan_id,i.dokumen_id)=(d.perusahaan_id,d.id)
   JOIN LATERAL(SELECT x.* FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY x.revisi DESC LIMIT 1)v ON true
   WHERE d.perusahaan_id=t
  UNION ALL
  SELECT 'aset_lama',h.id,h.pemasok_id,k.nama,coalesce(h.nomor_tagihan,h.referensi)
   FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(h.perusahaan_id,h.pemasok_id)
   WHERE h.perusahaan_id=t AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id)=(t,h.id))
 ), events AS(
  -- Unit recognition/reversal carries the cost and AP, exactly once per unit.
  SELECT r.module,r.root,e.jurnal_id journal,CASE WHEN e.jenis='balik'THEN b.snapshot->>'kredit'ELSE e.snapshot->>'kredit'END account,'akui'::text kind
   FROM roots r JOIN lajur.identitas_unit_pembelian65 u ON u.perusahaan_id=t AND u.dokumen_id=r.root AND r.module='aset'
   JOIN lajur.event_nonstok_kandidat e ON(e.perusahaan_id,e.perolehan_id)=(t,u.perolehan_id)
   LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis='akui'OR(e.jenis='balik'AND b.jenis='akui')
  UNION ALL
  -- Parent allocation uses the original DP; it is not repeated for each unit.
  SELECT r.module,r.root,e.jurnal_id,CASE WHEN e.jenis='balik'THEN b.snapshot->>'debit'ELSE e.snapshot->>'debit'END,'alokasi'
   FROM roots r JOIN lajur.peristiwa_pembelian_aset65 e ON(e.perusahaan_id,e.dokumen_id)=(t,r.root)AND r.module='aset'
   LEFT JOIN lajur.peristiwa_pembelian_aset65 b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis='alokasi'OR(e.jenis='balik'AND b.jenis='alokasi')
  UNION ALL
  -- Existing legacy asset invoices retain their own immutable historical events.
  SELECT r.module,r.root,e.jurnal_id,
   CASE coalesce(b.jenis,e.jenis)WHEN'akui'THEN coalesce(b.snapshot,e.snapshot)->>'kredit'ELSE coalesce(b.snapshot,e.snapshot)->>'debit'END,
   coalesce(b.jenis,e.jenis)
   FROM roots r JOIN lajur.event_nonstok_kandidat e ON(e.perusahaan_id,e.perolehan_id)=(t,r.root)AND r.module='aset_lama'
   LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis IN('akui','alokasi','bayar')OR(e.jenis='balik'AND b.jenis IN('akui','alokasi','bayar'))
  UNION ALL
  -- The same payment27 record used by stock purchases; no copied asset payment.
  SELECT r.module,r.root,p.jurnal_id,p.akun_utang,'bayar' FROM roots r JOIN lajur.pembayaran_pembelian p ON(p.perusahaan_id,p.tagihan_id)=(t,r.root)AND r.module='aset'
 ), ledger AS(
  SELECT e.module,e.root,e.account,e.kind,j.tanggal AS hari_jurnal,sum(b.kredit::numeric-b.debit::numeric)delta
   FROM events e JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(t,e.journal)
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id,b.akun)=(t,j.id,e.account)
   WHERE j.tanggal<=p_cutoff GROUP BY e.module,e.root,e.account,e.kind,j.id,j.tanggal
 ), grouped AS(
  SELECT l.module,l.root,l.account,min(l.hari_jurnal)FILTER(WHERE l.kind='akui')first_day,
   coalesce(sum(l.delta)FILTER(WHERE l.kind='akui'),0)gross,sum(l.delta)remaining FROM ledger l GROUP BY l.module,l.root,l.account
 )
 SELECT r.module,r.root,row_number()OVER(PARTITION BY r.module,r.root ORDER BY g.account)::integer,r.supplier,r.supplier_name,g.first_day,NULL::date,r.number,
  g.gross,g.gross-g.remaining,g.remaining,g.account FROM grouped g JOIN roots r ON(r.module,r.root)=(g.module,g.root);
END $$;
REVOKE ALL ON FUNCTION lajur.posisi_utang_aset65(date)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.posisi_utang_aset65(date)TO lajur_pilot_a,lajur_pilot_b;
