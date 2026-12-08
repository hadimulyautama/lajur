-- One neutral purchase-VAT calculator; stock60 and asset66 call this same helper.
CREATE FUNCTION lajur._pajak_item_pembelian66(t uuid,p_faktur date,p_ref text,p_nilai bigint,p_mode text,p_pajak uuid,p_pencatatan text)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE m lajur.pajak%ROWTYPE;v lajur.versi_pajak%ROWTYPE;akhir date;account text;tax jsonb;
 net numeric:=p_nilai;vat numeric;gross numeric;cost numeric;
BEGIN
 IF p_faktur IS NULL OR NOT isfinite(p_faktur)OR p_nilai IS NULL OR p_nilai<=0 OR p_nilai>100000000000000
 OR p_ref IS NULL OR btrim(p_ref)=''OR p_mode IS NULL OR p_mode NOT IN('termasuk','belum_termasuk')
 OR p_pencatatan IS NULL OR p_pencatatan NOT IN('masukan','persediaan','aset')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih mode, katalog dan pencatatan PPN item';END IF;
 SELECT * INTO m FROM lajur.pajak WHERE(perusahaan_id,id)=(t,p_pajak);
 IF m.id IS NULL OR NOT m.aktif OR m.arah<>'beli'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN pembelian aktif milik perusahaan';END IF;
 SELECT * INTO v FROM lajur.versi_pajak WHERE(perusahaan_id,pajak_id)=(t,m.id)AND mulai<=p_faktur ORDER BY mulai DESC LIMIT 1;
 IF v.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN belum tersedia pada tanggal faktur';END IF;
 SELECT coalesce(v.sampai,min(x.mulai)-1)INTO akhir FROM lajur.versi_pajak x WHERE(x.perusahaan_id,x.pajak_id)=(t,m.id)AND x.mulai>v.mulai;
 IF akhir IS NOT NULL AND p_faktur>akhir THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tidak ada versi PPN efektif pada tanggal faktur';END IF;
 IF v.metode<>'umum'OR v.perlakuan NOT IN('terutang','nol')OR v.tarif IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN efektif belum didukung Tagihan Pembelian';END IF;
 IF p_mode='termasuk'THEN vat:=round(p_nilai::numeric*v.tarif/(100+v.tarif));net:=p_nilai-vat;ELSE vat:=round(p_nilai::numeric*v.tarif/100);END IF;
 IF p_pencatatan='masukan'THEN
  account:=v.akun;
  IF NOT lajur._akun_masukan_pembelian60(t,account)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='PPN Masukan memerlukan akun aset debit aktif yang terpisah dari persediaan dan Kas & Bank';END IF;
 END IF;
 tax:=jsonb_build_object('pajak_id',m.id,'kode',m.kode,'nama',m.nama,'id_versi',v.id,'mulai',v.mulai,'sampai',akhir,'tarif',v.tarif,'metode',v.metode,'perlakuan',v.perlakuan,
 'dasar_hukum',v.referensi,'pasal',v.pasal,'referensi_bukti',p_ref,'mode',p_mode,'pencatatan',p_pencatatan,'akun',account);
 gross:=net+vat;cost:=CASE WHEN account IS NULL THEN gross ELSE net END;
 IF net<1 OR vat<0 OR gross<1 OR cost<1 OR gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai neto dan bruto setiap item harus positif dan dalam batas jurnal';END IF;
 RETURN jsonb_build_object('nilai_input',p_nilai,'nilai_dasar',net::bigint,'ppn',vat::bigint,'bruto',gross::bigint,'nilai',cost::bigint,'akun_pajak',account,'data_pajak',tax);
END $$;
REVOKE ALL ON FUNCTION lajur._pajak_item_pembelian66(uuid,date,text,bigint,text,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Ephemeral server-only context. Existing context65 owns its lifetime and scope.
CREATE TABLE lajur.konteks_pajak_anak66(
 perusahaan_id uuid NOT NULL,backend integer NOT NULL,transaksi bigint NOT NULL,perolehan_id uuid NOT NULL,pajak jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,backend,transaksi,perolehan_id),
 FOREIGN KEY(perusahaan_id,backend,transaksi,perolehan_id)REFERENCES lajur.konteks_pembelian_anak65(perusahaan_id,backend,transaksi,perolehan_id)ON DELETE CASCADE,
 CHECK(jsonb_typeof(pajak)='object')
);
ALTER TABLE lajur.konteks_pajak_anak66 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.konteks_pajak_anak66 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.konteks_pajak_anak66 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.konteks_pajak_anak66 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
