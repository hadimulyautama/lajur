-- PRIVATE UNINSTALLED SUCCESSOR: paid direct-Goods advance producer only.
-- Not a release installer. Allocation/AP integration and closed77 catalogue,
-- readiness/recovery and scoped native execution admission remain mandatory.
-- No host, new role, public grant, fake PO or Asset65 identity.
SET LOCAL ROLE lajur_pilot_owner;

CREATE FUNCTION lajur._perintah_dp_barang_langsung77(p jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $dp338$
DECLARE i jsonb;k text;ids uuid[];
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'
 OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input'])
 OR p-ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format DP Barang Langsung tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','document_id','kind','action','reason']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe DP Barang Langsung tidak sesuai';END IF;
 END LOOP;
 PERFORM lajur._id_penerimaan68(p->>'company_id');
 ids:=ARRAY[lajur._id_penerimaan68(p->>'request_id'),lajur._id_penerimaan68(p->>'event_id'),lajur._id_penerimaan68(p->>'document_id')];
 IF(SELECT count(DISTINCT x)FROM unnest(ids)x)<>3
 OR p->>'kind'<>'direct_goods_advance'OR p->>'action'<>'create'OR p->'revision'IS DISTINCT FROM'0'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis, tindakan atau identitas DP Barang Langsung tidak sesuai';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,false);
 IF p?'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'
 OR p->>'fingerprint'!~'^[0-9a-f]{64}$')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru';END IF;
 i:=p->'input';
 IF jsonb_typeof(i)IS DISTINCT FROM'object'
 OR NOT(i?&ARRAY['supplier_id','date','amount_minor','cash_account','reference','default_revision'])
 OR i-ARRAY['supplier_id','date','amount_minor','cash_account','reference','default_revision']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian DP Barang Langsung tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['supplier_id','date','amount_minor','cash_account','reference']LOOP
  IF jsonb_typeof(i->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe isian DP tidak sesuai';END IF;
  PERFORM lajur._teks_penerimaan68(i->>k,240,true);
 END LOOP;
 PERFORM lajur._id_penerimaan68(i->>'supplier_id');
 IF(i->>'date')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR NOT isfinite((i->>'date')::date)
 OR(i->>'amount_minor')!~'^[1-9][0-9]{0,14}$'OR(i->>'amount_minor')::numeric>100000000000000
 OR jsonb_typeof(i->'default_revision')IS DISTINCT FROM'number'
 OR(i->>'default_revision')!~'^[1-9][0-9]{0,6}$'OR(i->>'default_revision')::integer>1000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, nominal atau versi default DP tidak sah';END IF;
 RETURN p;
END $dp338$;

CREATE FUNCTION lajur._plan_dp_barang_langsung77(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $dp338$
DECLARE p jsonb:=lajur._perintah_dp_barang_langsung77(p_raw);t uuid;a uuid;role_id oid;
 i jsonb:=p->'input';supplier lajur.kontak%ROWTYPE;profile jsonb;cash jsonb;periods jsonb;
 day date:=(i->>'date')::date;n bigint:=(i->>'amount_minor')::bigint;journal jsonb;dp_label text;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF EXISTS(SELECT FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,(p->>'document_id')::uuid))
 OR EXISTS(SELECT FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,dokumen_id)=(t,(p->>'document_id')::uuid))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; periksa hasil Simpan';END IF;
 SELECT *INTO STRICT supplier FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(i->>'supplier_id')::uuid)
 AND aktif AND'pemasok'=ANY(tipe);
 IF day>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal DP tidak boleh di masa depan';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 profile:=lajur.akun_pembelian_default77();
 IF profile->>'company_id'IS DISTINCT FROM t::text
 OR(profile->>'revision')::integer IS DISTINCT FROM(i->>'default_revision')::integer THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Default Pembelian berubah; muat ulang pratinjau';END IF;
 PERFORM lajur._validasi_dp_pembelian77(t,profile->>'advance_account');
 cash:=lajur._rekening_pembayaran27(t,i->>'cash_account','kas');
 IF profile->>'advance_account'=i->>'cash_account'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun DP dan kas harus berbeda';END IF;
 SELECT nama INTO STRICT dp_label FROM lajur.rekening
 WHERE(perusahaan_id,kode)=(t,profile->>'advance_account');
 journal:=jsonb_build_array(
  jsonb_build_object('account',profile->>'advance_account','label',dp_label,'debit_minor',n::text,'credit_minor','0'),
  jsonb_build_object('account',i->>'cash_account','label',cash->>'nama','debit_minor','0','credit_minor',n::text));
 RETURN jsonb_build_object('command',p-'fingerprint','company_id',t,'actor_id',a,'principal_oid',role_id,
 'input',i,'date',day,'amount_minor',n::text,'supplier_id',supplier.id,'supplier_label',supplier.nama,
 'purchase_defaults',profile,'source_kind','paid_supplier_advance_without_po',
 'preview',jsonb_build_object('kind',p->>'kind','action','create','date',day,
 'supplier',jsonb_build_object('value',supplier.id,'label',supplier.nama),'amount_minor',n::text,
 'cash_change_minor',(-n)::text,
 'cash_effects',jsonb_build_array(jsonb_build_object(
  'account',jsonb_build_object('value',i->>'cash_account','label',cash->>'nama'),'change_minor',(-n)::text)),
 'advance_effects','[]'::jsonb,'invoice_effects','[]'::jsonb,
 'journal',journal,'reversal_journal','[]'::jsonb,
 'message','DP terbayar mengurangi kas/bank dan menambah uang muka pemasok; belum membentuk pesanan, tagihan, stok atau aset.'),
 'periods',periods,'invoice_rows','[]'::jsonb);
END $dp338$;

CREATE FUNCTION lajur._apply_dp_barang_langsung77(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $dp338$
DECLARE p jsonb:=lajur._perintah_dp_barang_langsung77(p_raw);t uuid;a uuid;role_id oid;
 key uuid:=(p->>'request_id')::uuid;event uuid:=(p->>'event_id')::uuid;doc uuid:=(p->>'document_id')::uuid;
 post_id uuid;inverse_id uuid;post_key uuid;inverse_key uuid;keys uuid[];new_ids uuid[];known jsonb;
 i jsonb:=p->'input';profile jsonb;plan jsonb;lines jsonb;day date;yr integer;seq bigint;number text;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;
 post_id:=lajur._kunci_anak_pembelian65(event,doc,'posting71');
 inverse_id:=lajur._kunci_anak_pembelian65(event,doc,'inverse71');
 post_key:=lajur._kunci_anak_pembelian65(key,event,'posting71');
 inverse_key:=lajur._kunci_anak_pembelian65(key,event,'inverse71');keys:=ARRAY[key,post_key,inverse_key];
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR post_id=inverse_id OR post_id IN(doc,event)OR inverse_id IN(doc,event)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak uang pemasok bertabrakan';END IF;
 PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);
 known:=lajur._status_supplier_money71(t,a,role_id,key,p);
 IF known IS NOT NULL THEN
  IF known->>'state'='cancelled'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup tanpa posting';END IF;
  RETURN known;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71',p,event)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/uang-pemasok71/'||t::text||'/'||doc::text,0));
 -- Canonical supplier71 namespace fence: after genuine replay, before masters.
 new_ids:=ARRAY[event,post_id,inverse_id,doc];
 IF(SELECT count(DISTINCT x)FROM unnest(new_ids)x)<>cardinality(new_ids)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas DP lintas modul bertabrakan';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,new_ids,ARRAY[]::uuid[]);
 profile:=lajur.kunci_akun_pembelian_default77((i->>'default_revision')::integer);
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(i->>'supplier_id')::uuid)FOR SHARE;
 plan:=lajur._plan_dp_barang_langsung77(t,a,p);
 IF encode(sha256(convert_to(plan::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, akun atau periode berubah; periksa dampak terbaru';END IF;
 day:=(plan->>'date')::date;yr:=extract(year FROM day)::integer;
 INSERT INTO lajur.nomor_uang_pemasok71 AS c VALUES(t,'direct_goods_advance',yr,1)
 ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
 number:='DPB-'||yr::text||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
 INSERT INTO lajur.dokumen_uang_pemasok71 VALUES(t,doc,'direct_goods_advance',(i->>'supplier_id')::uuid,yr,seq,number);
 SELECT jsonb_agg(jsonb_build_object('akun',x->>'account','debit',(x->>'debit_minor')::bigint,
 'kredit',(x->>'credit_minor')::bigint)ORDER BY ord)INTO lines
 FROM jsonb_array_elements(plan->'preview'->'journal')WITH ORDINALITY rows(x,ord);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(post_id,t,a,number||' · '||(i->>'reference'),lines);
 PERFORM lajur.posting_draf(post_id,1,day,post_key);
 INSERT INTO lajur.versi_uang_pemasok71(perusahaan_id,dokumen_id,jenis,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
 aksi,status,tanggal,jumlah,posting_id,pembalik_id,payload,snapshot)
 VALUES(t,doc,'direct_goods_advance',1,event,NULL,key,a,session_user::name,role_id,'create','aktif',day,
 (i->>'amount_minor')::bigint,post_id,NULL,p,plan);
 INSERT INTO lajur.leg_uang_pemasok71(perusahaan_id,id,dokumen_id,versi_id,jenis,tanggal,jumlah,akun_kas,akun_dp,jurnal_id,permintaan_id,pengguna_id)
 VALUES(t,post_id,doc,event,'direct_goods_advance',day,(i->>'amount_minor')::bigint,i->>'cash_account',
 profile->>'advance_account',post_id,post_key,a);
 -- Supplier-money has a parent VERSION event and a separate child journal.
 -- Preserve its canonical typed journal/audit guard and parent nonce binding.
 PERFORM lajur._jaga_leg_supplier_money71(t,post_id);
 IF lajur._status_supplier_money71(t,a,role_id,key,p)IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi dan nonce induk uang pemasok belum terikat';END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',1,'number',number,'replayed',false);
END $dp338$;

CREATE FUNCTION lajur._jaga_dp_barang_langsung77(t uuid,leg uuid)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $dp338$
DECLARE e lajur.leg_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;
 h lajur.dokumen_uang_pemasok71%ROWTYPE;j lajur.jurnal%ROWTYPE;expected jsonb;actual jsonb;i jsonb;
BEGIN
 SELECT *INTO STRICT e FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,leg);
 SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.versi_id);
 SELECT *INTO STRICT h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.dokumen_id);
 i:=v.payload->'input';
 IF e.jenis<>'direct_goods_advance'OR h.jenis<>e.jenis OR v.jenis<>e.jenis OR e.asal_id IS NOT NULL
 OR v.revisi<>1 OR v.aksi<>'create'OR v.status<>'aktif'OR v.asal_id IS NOT NULL
 OR e.id<>v.posting_id OR v.pembalik_id IS NOT NULL OR e.pengguna_id<>v.pengguna_id
 OR e.dp_scope IS NOT NULL OR e.dp_owner IS NOT NULL OR e.dp_event IS NOT NULL
 OR(h.pemasok_id,e.tanggal,e.jumlah,e.akun_kas,e.akun_dp)IS DISTINCT FROM
 ((i->>'supplier_id')::uuid,(i->>'date')::date,(i->>'amount_minor')::bigint,i->>'cash_account',v.snapshot->'purchase_defaults'->>'advance_account')
 OR e.id<>lajur._kunci_anak_pembelian65(v.id,v.dokumen_id,'posting71')
 OR e.permintaan_id<>lajur._kunci_anak_pembelian65(v.permintaan_id,v.id,'posting71')
 OR EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 WHERE(perusahaan_id,leg_id)=(t,e.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber DP Barang Langsung tidak sesuai';END IF;
 SELECT *INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,e.jurnal_id);
 IF(j.permintaan_id,j.diposting_oleh,j.tanggal,j.draf_id,j.revisi_draf)IS DISTINCT FROM
 (e.permintaan_id,e.pengguna_id,e.tanggal,e.id,1)
 OR NOT EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,j.id,e.pengguna_id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal dan audit pembayaran DP tidak sesuai';END IF;
 expected:=jsonb_build_array(jsonb_build_array(e.akun_dp,e.jumlah,0::bigint),jsonb_build_array(e.akun_kas,0::bigint,e.jumlah));
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO actual
 FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);
 IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='DP harus satu debit uang muka dan satu kredit kas';END IF;
END $dp338$;

-- No new EXECUTE privilege: public facade71 remains the admitted entry.
REVOKE ALL ON FUNCTION
 lajur._perintah_dp_barang_langsung77(jsonb),
 lajur._plan_dp_barang_langsung77(uuid,uuid,jsonb),
 lajur._apply_dp_barang_langsung77(uuid,uuid,jsonb),
 lajur._jaga_dp_barang_langsung77(uuid,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- Body patch/constraints are generated separately from exact saved catalogue
-- and canonical71 sources. DO NOT RUN THIS FRAGMENT independently.
-- PRIVATE UNINSTALLED source339: typed direct-Goods allocation and one AP projection.
-- Execute only as part of source-bound closed77 successor under scoped review.
SET LOCAL ROLE lajur_pilot_owner;

CREATE TABLE lajur.referensi_dp_barang_langsung77(
 perusahaan_id uuid NOT NULL,leg_id uuid NOT NULL,dp_leg_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,leg_id),
 FOREIGN KEY(perusahaan_id,leg_id)REFERENCES lajur.leg_uang_pemasok71(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,dp_leg_id)REFERENCES lajur.leg_uang_pemasok71(perusahaan_id,id),
 CHECK(leg_id<>dp_leg_id)
);
CREATE INDEX saldo_dp_barang_langsung77 ON lajur.referensi_dp_barang_langsung77(perusahaan_id,dp_leg_id,leg_id);
ALTER TABLE lajur.referensi_dp_barang_langsung77 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.referensi_dp_barang_langsung77 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant ON lajur.referensi_dp_barang_langsung77
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.referensi_dp_barang_langsung77
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.referensi_dp_barang_langsung77
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE CONSTRAINT TRIGGER bukti_dp_langsung77 AFTER INSERT ON lajur.referensi_dp_barang_langsung77
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_supplier_money71();

CREATE FUNCTION lajur._alokasi_dp_barang_langsung77(t uuid,doc uuid,cutoff date DEFAULT NULL)
RETURNS TABLE(jumlah bigint,histori text)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $alloc339$
DECLARE n numeric;history jsonb;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())
 OR(cutoff IS NOT NULL AND NOT isfinite(cutoff))THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan atau cutoff alokasi tidak sesuai';END IF;
 SELECT coalesce(sum(a.jumlah::numeric),0),coalesce(jsonb_agg(
  jsonb_build_array(a.id,a.leg_id,r.dp_leg_id,a.tagihan_id,a.sumber,a.jumlah,l.jurnal_id,l.tanggal)
  ORDER BY a.id),'[]')INTO n,history
 FROM lajur.alokasi_bayar_pemasok71 a JOIN lajur.leg_uang_pemasok71 l
 ON(l.perusahaan_id,l.id)=(a.perusahaan_id,a.leg_id)
 JOIN lajur.referensi_dp_barang_langsung77 r ON(r.perusahaan_id,r.leg_id)=(l.perusahaan_id,l.id)
 JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(l.perusahaan_id,l.jurnal_id)
 WHERE(a.perusahaan_id,a.tagihan_id,l.jenis)=(t,doc,'direct_goods_allocation')
 AND l.asal_id IS NULL AND(cutoff IS NULL OR j.tanggal<=cutoff);
 IF n<0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah alokasi Barang tidak sah';END IF;
 RETURN QUERY SELECT n::bigint,encode(sha256(convert_to(history::text,'UTF8')),'hex');
END $alloc339$;

CREATE FUNCTION lajur._sumber_dp_barang_langsung77(t uuid,source jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $alloc339$
DECLARE h lajur.dokumen_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;
 e lajur.leg_uang_pemasok71%ROWTYPE;n numeric;history jsonb;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE NO_DATA_FOUND;END IF;
 SELECT *INTO STRICT h FROM lajur.dokumen_uang_pemasok71
 WHERE(perusahaan_id,id,jenis)=(t,(source->>'document_id')::uuid,'direct_goods_advance');
 SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,dokumen_id)=(t,h.id)ORDER BY revisi DESC LIMIT 1;
 IF(v.id,v.revisi,v.status,v.jenis)IS DISTINCT FROM((source->>'version_id')::uuid,
 (source->>'revision')::integer,'aktif'::text,'direct_goods_advance'::text)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi DP terbayar berubah';END IF;
 SELECT *INTO STRICT e FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id,jenis)=(t,v.posting_id,'direct_goods_advance');
 PERFORM lajur._jaga_dp_barang_langsung77(t,e.id);
 SELECT coalesce(sum(l.jumlah::numeric),0),coalesce(jsonb_agg(jsonb_build_array(l.id,l.jumlah,l.jurnal_id)ORDER BY l.id),'[]')
 INTO n,history FROM lajur.referensi_dp_barang_langsung77 r JOIN lajur.leg_uang_pemasok71 l
 ON(l.perusahaan_id,l.id)=(r.perusahaan_id,r.leg_id)
 WHERE(r.perusahaan_id,r.dp_leg_id,l.jenis)=(t,e.id,'direct_goods_allocation')AND l.asal_id IS NULL;
 IF n<0 OR n>e.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi melampaui DP terbayar';END IF;
 RETURN jsonb_build_object('document_id',h.id,'version_id',v.id,'revision',v.revisi,'leg_id',e.id,
 'supplier_id',h.pemasok_id,'date',e.tanggal,'amount_minor',e.jumlah::text,'allocated_minor',n::bigint::text,
 'remaining_minor',(e.jumlah-n)::bigint::text,'advance_account',e.akun_dp,'journal_id',e.jurnal_id,
 'request_id',e.permintaan_id,'allocation_history',encode(sha256(convert_to(history::text,'UTF8')),'hex'));
END $alloc339$;

CREATE FUNCTION lajur._perintah_alokasi_dp_barang_langsung77(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $alloc339$
DECLARE i jsonb;s jsonb;k text;ids uuid[];
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'
 OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input'])
 OR p-ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format alokasi DP Barang Langsung tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','document_id','kind','action','reason']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe alokasi DP tidak sesuai';END IF;
 END LOOP;
 PERFORM lajur._id_penerimaan68(p->>'company_id');
 ids:=ARRAY[lajur._id_penerimaan68(p->>'request_id'),lajur._id_penerimaan68(p->>'event_id'),lajur._id_penerimaan68(p->>'document_id')];
 IF(SELECT count(DISTINCT x)FROM unnest(ids)x)<>3 OR p->>'kind'<>'direct_goods_allocation'
 OR p->>'action'<>'create'OR p->'revision'IS DISTINCT FROM'0'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis, tindakan atau identitas alokasi tidak sesuai';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,false);
 IF p?'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'
 OR p->>'fingerprint'!~'^[0-9a-f]{64}$')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru';END IF;
 i:=p->'input';
 IF jsonb_typeof(i)IS DISTINCT FROM'object'OR NOT(i?&ARRAY['advance','invoice','date','amount_minor','reference'])
 OR i-ARRAY['advance','invoice','date','amount_minor','reference']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian alokasi tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['date','amount_minor','reference']LOOP
  IF jsonb_typeof(i->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe isian alokasi tidak sesuai';END IF;
  PERFORM lajur._teks_penerimaan68(i->>k,240,true);
 END LOOP;
 IF(i->>'date')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR NOT isfinite((i->>'date')::date)
 OR(i->>'amount_minor')!~'^[1-9][0-9]{0,14}$'OR(i->>'amount_minor')::numeric>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal alokasi tidak sah';END IF;
 FOREACH k IN ARRAY ARRAY['advance','invoice']LOOP
  s:=i->k;
  IF jsonb_typeof(s)IS DISTINCT FROM'object'OR NOT(s?&ARRAY['document_id','version_id','revision'])
  OR s-(CASE WHEN k='invoice'THEN ARRAY['scope','document_id','version_id','revision']ELSE ARRAY['document_id','version_id','revision']END)::text[]<>'{}'::jsonb
  OR jsonb_typeof(s->'document_id')IS DISTINCT FROM'string'OR jsonb_typeof(s->'version_id')IS DISTINCT FROM'string'
  OR jsonb_typeof(s->'revision')IS DISTINCT FROM'number'OR(s->>'revision')!~'^[1-9][0-9]{0,6}$'
  OR(s->>'revision')::integer>1000000 OR(k='invoice'AND s->>'scope'IS DISTINCT FROM'direct_goods')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber DP dan invoice wajib bertipe dan berversi';END IF;
  PERFORM lajur._id_penerimaan68(s->>'document_id'),lajur._id_penerimaan68(s->>'version_id');
  IF(s->>'document_id')IN(p->>'document_id',p->>'event_id',p->>'request_id')
  OR(s->>'version_id')IN(p->>'document_id',p->>'event_id',p->>'request_id')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber dan permintaan bertabrakan';END IF;
 END LOOP;
 IF i->'advance'->>'document_id'=i->'invoice'->>'document_id'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='DP dan invoice harus sumber yang berbeda';END IF;
 RETURN p;
END $alloc339$;

CREATE FUNCTION lajur._plan_alokasi_dp_barang_langsung77(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $alloc339$
DECLARE p jsonb:=lajur._perintah_alokasi_dp_barang_langsung77(p_raw);t uuid;a uuid;role_id oid;i jsonb:=p->'input';
 dp jsonb;invoice jsonb;periods jsonb;day date:=(i->>'date')::date;n bigint:=(i->>'amount_minor')::bigint;
 supplier_label text;dp_label text;ap_label text;dp_number text;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF EXISTS(SELECT FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,(p->>'document_id')::uuid))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; periksa hasil Simpan';END IF;
 dp:=lajur._sumber_dp_barang_langsung77(t,i->'advance');
 invoice:=lajur._sumber_invoice_supplier71(t,i->'invoice');
 IF dp->>'supplier_id'IS DISTINCT FROM invoice->>'supplier_id'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok DP dan tagihan berbeda';END IF;
 SELECT nama INTO supplier_label FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(dp->>'supplier_id')::uuid)AND aktif AND'pemasok'=ANY(tipe);
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 IF n>(dp->>'remaining_minor')::bigint OR n>(invoice->>'remaining_minor')::bigint THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa DP atau tagihan';END IF;
 IF day<(dp->>'date')::date OR day<(invoice->>'date')::date
 OR day>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal alokasi tidak sah';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 PERFORM lajur._validasi_dp_pembelian77(t,dp->>'advance_account');
 IF NOT lajur.akun_biaya_terutang_sesuai(t,invoice->>'account','utang')OR invoice->>'account'=dp->>'advance_account'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun alokasi tidak sesuai sumber';END IF;
 SELECT nama INTO STRICT dp_label FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,dp->>'advance_account');
 SELECT nama INTO STRICT ap_label FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,invoice->>'account');
 SELECT d.nomor INTO STRICT dp_number FROM lajur.dokumen_uang_pemasok71 d
 WHERE(d.perusahaan_id,d.id,d.jenis)=(t,(dp->>'document_id')::uuid,'direct_goods_advance');
 IF invoice->>'number'IS NULL OR invoice->>'number'='' THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas tagihan kanonis belum lengkap';END IF;
 RETURN jsonb_build_object('command',p-'fingerprint','company_id',t,'actor_id',a,'principal_oid',role_id,
 'input',i,'date',day,'amount_minor',n::text,'supplier_id',dp->>'supplier_id','source',dp,'periods',periods,
 'invoice_rows',jsonb_build_array(jsonb_build_object('source',i->'invoice','account',invoice->>'account','amount_minor',n::text)),
 'invoice_snapshot',invoice,'preview',jsonb_build_object(
 'kind',p->>'kind','action','create','date',day,
 'supplier',jsonb_build_object('value',dp->>'supplier_id','label',supplier_label),
 'amount_minor',n::text,'cash_change_minor','0','cash_effects','[]'::jsonb,
 'advance_effects',jsonb_build_array(jsonb_build_object(
  'source',jsonb_build_object('scope','direct_goods_advance','document_id',dp->>'document_id',
   'version_id',dp->>'version_id','revision',(dp->>'revision')::integer),
  'number',dp_number,'before_minor',dp->>'remaining_minor','after_minor',((dp->>'remaining_minor')::bigint-n)::text)),
 'invoice_effects',jsonb_build_array(jsonb_build_object(
  'source',i->'invoice','number',invoice->>'number',
  'account',jsonb_build_object('value',invoice->>'account','label',ap_label),
  'before_minor',invoice->>'remaining_minor','after_minor',((invoice->>'remaining_minor')::bigint-n)::text,
  'applied_before_minor','0','applied_after_minor',n::text)),
 'journal',jsonb_build_array(
  jsonb_build_object('account',invoice->>'account','label',ap_label,'debit_minor',n::text,'credit_minor','0'),
  jsonb_build_object('account',dp->>'advance_account','label',dp_label,'debit_minor','0','credit_minor',n::text)),
 'reversal_journal','[]'::jsonb,
 'message','Alokasi memakai DP pemasok yang sudah dibayar dan mengurangi utang tagihan; tidak menarik kas/bank lagi.'));
END $alloc339$;

CREATE FUNCTION lajur._apply_alokasi_dp_barang_langsung77(p_t uuid,p_actor uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $alloc339$
DECLARE p jsonb:=lajur._perintah_alokasi_dp_barang_langsung77(p_raw);t uuid;a uuid;role_id oid;i jsonb:=p->'input';
 key uuid:=(p->>'request_id')::uuid;event uuid:=(p->>'event_id')::uuid;doc uuid:=(p->>'document_id')::uuid;
 post_id uuid;inverse_id uuid;post_key uuid;inverse_key uuid;keys uuid[];new_ids uuid[];known jsonb;root uuid;
 dp jsonb;plan jsonb;lines jsonb;day date;yr integer;seq bigint;number text;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t::text IS DISTINCT FROM p->>'company_id'THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;
 post_id:=lajur._kunci_anak_pembelian65(event,doc,'posting71');inverse_id:=lajur._kunci_anak_pembelian65(event,doc,'inverse71');
 post_key:=lajur._kunci_anak_pembelian65(key,event,'posting71');inverse_key:=lajur._kunci_anak_pembelian65(key,event,'inverse71');
 keys:=ARRAY[key,post_key,inverse_key];
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR post_id=inverse_id OR post_id IN(doc,event)OR inverse_id IN(doc,event)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak alokasi bertabrakan';END IF;
 PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);
 known:=lajur._status_supplier_money71(t,a,role_id,key,p);
 IF known IS NOT NULL THEN
  IF known->>'state'='cancelled'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup tanpa posting';END IF;
  RETURN known;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71',p,event)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai jalur lain';END IF;
 FOR root IN SELECT x FROM unnest(ARRAY[doc,(i->'advance'->>'document_id')::uuid])x ORDER BY x LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/uang-pemasok71/'||t::text||'/'||root::text,0));
 END LOOP;
 PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,(i->'invoice'->>'document_id')::uuid);
 -- Match canonical supplier71 locking for ALL owned parent/child ids.
 -- Source-document locks above retain their canonical order; master locks follow.
 new_ids:=ARRAY[event,post_id,inverse_id,doc,
  lajur._kunci_anak_pembelian65(post_id,(i->'invoice'->>'document_id')::uuid,'invoice71'),
  lajur._kunci_anak_pembelian65(inverse_id,(i->'invoice'->>'document_id')::uuid,'invoice71')];
 IF(SELECT count(DISTINCT x)FROM unnest(new_ids)x)<>cardinality(new_ids)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas alokasi lintas modul bertabrakan';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,new_ids,
  ARRAY[(i->'invoice'->>'document_id')::uuid,(i->'advance'->>'document_id')::uuid]);
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 dp:=lajur._sumber_dp_barang_langsung77(t,i->'advance');
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(dp->>'supplier_id')::uuid)FOR SHARE;
 plan:=lajur._plan_alokasi_dp_barang_langsung77(t,a,p);
 IF encode(sha256(convert_to(plan::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo DP atau tagihan berubah; periksa dampak terbaru';END IF;
 day:=(plan->>'date')::date;yr:=extract(year FROM day)::integer;
 INSERT INTO lajur.nomor_uang_pemasok71 AS c VALUES(t,'direct_goods_allocation',yr,1)
 ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
 number:='ADB-'||yr::text||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
 INSERT INTO lajur.dokumen_uang_pemasok71 VALUES(t,doc,'direct_goods_allocation',(dp->>'supplier_id')::uuid,yr,seq,number);
 SELECT jsonb_agg(jsonb_build_object('akun',x->>'account','debit',(x->>'debit_minor')::bigint,'kredit',(x->>'credit_minor')::bigint)ORDER BY ord)
 INTO lines FROM jsonb_array_elements(plan->'preview'->'journal')WITH ORDINALITY rows(x,ord);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(post_id,t,a,number||' · '||(i->>'reference'),lines);
 PERFORM lajur.posting_draf(post_id,1,day,post_key);
 INSERT INTO lajur.versi_uang_pemasok71(perusahaan_id,dokumen_id,jenis,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
 aksi,status,tanggal,jumlah,posting_id,pembalik_id,payload,snapshot)
 VALUES(t,doc,'direct_goods_allocation',1,event,NULL,key,a,session_user::name,role_id,'create','aktif',day,
 (i->>'amount_minor')::bigint,post_id,NULL,p,plan);
 INSERT INTO lajur.leg_uang_pemasok71(perusahaan_id,id,dokumen_id,versi_id,jenis,tanggal,jumlah,akun_kas,dp_scope,dp_owner,dp_event,akun_dp,jurnal_id,permintaan_id,pengguna_id)
 VALUES(t,post_id,doc,event,'direct_goods_allocation',day,(i->>'amount_minor')::bigint,NULL,'direct_goods_advance',
 (dp->>'document_id')::uuid,(dp->>'leg_id')::uuid,dp->>'advance_account',post_id,post_key,a);
 INSERT INTO lajur.referensi_dp_barang_langsung77 VALUES(t,post_id,(dp->>'leg_id')::uuid);
 INSERT INTO lajur.alokasi_bayar_pemasok71 VALUES(t,post_id,
 lajur._kunci_anak_pembelian65(post_id,(i->'invoice'->>'document_id')::uuid,'invoice71'),NULL,
 (i->'invoice'->>'document_id')::uuid,i->'invoice',plan->'invoice_snapshot'->>'account',(i->>'amount_minor')::bigint);
 -- Supplier-money has a parent VERSION event and a separate child journal.
 -- Preserve its canonical typed journal/audit guard and parent nonce binding.
 PERFORM lajur._jaga_leg_supplier_money71(t,post_id);
 IF lajur._status_supplier_money71(t,a,role_id,key,p)IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi dan nonce induk uang pemasok belum terikat';END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',1,'number',number,'replayed',false);
END $alloc339$;

CREATE FUNCTION lajur._jaga_alokasi_dp_barang_langsung77(t uuid,leg uuid)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $alloc339$
DECLARE e lajur.leg_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;
 h lajur.dokumen_uang_pemasok71%ROWTYPE;r lajur.referensi_dp_barang_langsung77%ROWTYPE;
 dp jsonb;invoice jsonb;i jsonb;
BEGIN
 SELECT *INTO STRICT e FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,leg);
 SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.versi_id);
 SELECT *INTO STRICT h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.dokumen_id);
 SELECT *INTO STRICT r FROM lajur.referensi_dp_barang_langsung77 WHERE(perusahaan_id,leg_id)=(t,e.id);
 i:=v.payload->'input';dp:=lajur._sumber_dp_barang_langsung77(t,i->'advance');
 invoice:=lajur._sumber_invoice_supplier71(t,i->'invoice');
 IF e.jenis<>'direct_goods_allocation'OR h.jenis<>e.jenis OR v.jenis<>e.jenis OR e.asal_id IS NOT NULL
 OR v.revisi<>1 OR v.aksi<>'create'OR v.status<>'aktif'OR v.asal_id IS NOT NULL OR e.akun_kas IS NOT NULL
 OR(e.dp_scope,e.dp_owner,e.dp_event,e.akun_dp,r.dp_leg_id,h.pemasok_id)IS DISTINCT FROM
 ('direct_goods_advance'::text,(dp->>'document_id')::uuid,(dp->>'leg_id')::uuid,dp->>'advance_account',
 (dp->>'leg_id')::uuid,(dp->>'supplier_id')::uuid)
 OR dp->>'supplier_id'IS DISTINCT FROM invoice->>'supplier_id'
 OR e.tanggal<(dp->>'date')::date OR e.tanggal<(invoice->>'date')::date
 OR e.id<>lajur._kunci_anak_pembelian65(v.id,v.dokumen_id,'posting71')
 OR e.permintaan_id<>lajur._kunci_anak_pembelian65(v.permintaan_id,v.id,'posting71')
 OR NOT EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id,x.tagihan_id,x.akun_utang,x.jumlah,x.sumber)=
 (t,e.id,(i->'invoice'->>'document_id')::uuid,invoice->>'account',e.jumlah,i->'invoice'))
 OR(SELECT count(*)FROM lajur.alokasi_bayar_pemasok71 WHERE(perusahaan_id,leg_id)=(t,e.id))<>1 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti DP, invoice atau alokasi tidak sesuai';END IF;
 -- Original generic guard71 additionally verifies version, journal, audit,
 -- two exact AP/DP lines and the invoice attribution once. Do not bypass it.
END $alloc339$;

CREATE FUNCTION lajur._jaga_koreksi_stok_dp_langsung77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $alloc339$
BEGIN
 IF NEW.perusahaan_id IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE NO_DATA_FOUND;END IF;
 IF NEW.jenis='balik'AND EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 a
 JOIN lajur.leg_uang_pemasok71 l ON(l.perusahaan_id,l.id)=(a.perusahaan_id,a.leg_id)
 WHERE(a.perusahaan_id,a.tagihan_id,l.jenis)=(NEW.perusahaan_id,NEW.asal_id,'direct_goods_allocation'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat alokasi DP; sumber tidak dapat dihapus atau dipindahkan';END IF;
 RETURN NULL;
END $alloc339$;
CREATE CONSTRAINT TRIGGER jaga_alokasi_dp_langsung77 AFTER INSERT ON lajur.pembelian_barang_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_koreksi_stok_dp_langsung77();

REVOKE ALL ON FUNCTION
 lajur._alokasi_dp_barang_langsung77(uuid,uuid,date),
 lajur._sumber_dp_barang_langsung77(uuid,jsonb),
 lajur._perintah_alokasi_dp_barang_langsung77(jsonb),
 lajur._plan_alokasi_dp_barang_langsung77(uuid,uuid,jsonb),
 lajur._apply_alokasi_dp_barang_langsung77(uuid,uuid,jsonb),
 lajur._jaga_alokasi_dp_barang_langsung77(uuid,uuid),
 lajur._jaga_koreksi_stok_dp_langsung77()
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- PRIVATE source-bound integration for SOURCE-DP-PRODUCER338.sql.
-- The public facade keeps its signature/OID/ACL. No GRANT or host change.
DO $bind338$
DECLARE c jsonb;src text;definition text;before_attrs jsonb;after_attrs jsonb;f oid;
BEGIN
 FOR c IN SELECT *FROM jsonb_array_elements($payload338$[{"signature":"lajur._perintah_supplier_money71(jsonb)","before":"8bcb30e43fa75bfa887c7544f1a8c6f8328cf802956918f2a4c6c4d50e2383b5","after":"2ab0cfa947813f1ff61e6822dda4ad49351867bc2ef4dbe18cbac0293401f374","body":"\nDECLARE k text;v jsonb;s jsonb;i jsonb;row jsonb;amount numeric;total numeric:=0;ids uuid[];docs uuid[]:=ARRAY[]::uuid[];source_ids uuid[];\nBEGIN\n IF p->>'kind'='direct_goods_allocation'THEN RETURN lajur._perintah_alokasi_dp_barang_langsung77(p);END IF;\n\n IF p->>'kind'='direct_goods_advance'THEN RETURN lajur._perintah_dp_barang_langsung77(p);END IF;\n\n IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input'])\n OR p-ARRAY['company_id','request_id','event_id','document_id','revision','kind','action','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format perintah uang pemasok tidak sesuai';END IF;\n FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','document_id','kind','action','reason']LOOP\n  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe perintah uang pemasok tidak sesuai';END IF;\n END LOOP;\n ids:=ARRAY[lajur._id_penerimaan68(p->>'request_id'),lajur._id_penerimaan68(p->>'event_id'),lajur._id_penerimaan68(p->>'document_id')];\n PERFORM lajur._id_penerimaan68(p->>'company_id');\n IF(SELECT count(DISTINCT x)FROM unnest(ids)x)<>3 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan, versi dan dokumen harus berbeda';END IF;\n IF p->>'kind'NOT IN('advance_refund','batch_payment')OR p->>'action'NOT IN('create','update','delete')\n OR jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR p->>'revision'!~'^(0|[1-9][0-9]{0,6})$'\n OR(p->>'revision')::integer>1000000 OR(p->>'action'='create')IS DISTINCT FROM((p->>'revision')::integer=0)THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis, tindakan atau revisi uang pemasok tidak sesuai';END IF;\n PERFORM lajur._teks_penerimaan68(p->>'reason',240,p->>'action'<>'create');\n IF p?'fingerprint'AND p->'fingerprint'<>'null'::jsonb AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$')THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru';END IF;\n i:=p->'input';\n IF p->>'action'='delete'THEN\n  IF i IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memakai transaksi tersimpan';END IF;\n  RETURN p;\n END IF;\n IF jsonb_typeof(i)IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi isian transaksi';END IF;\n IF p->>'kind'='advance_refund'THEN\n  IF NOT(i?&ARRAY['source','date','amount_minor','cash_account','reference'])OR i-ARRAY['source','date','amount_minor','cash_account','reference']::text[]<>'{}'::jsonb THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom refund DP tidak sesuai';END IF;\n  s:=i->'source';\n  IF jsonb_typeof(s)IS DISTINCT FROM'object'OR NOT(s?&ARRAY['scope','owner_document_id','advance_event_id'])\n  OR s-ARRAY['scope','owner_document_id','advance_event_id']::text[]<>'{}'::jsonb\n  OR s->>'scope'NOT IN('goods_order','asset_purchase','legacy_acquisition')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber DP wajib eksplisit';END IF;\n  FOREACH k IN ARRAY ARRAY['scope','owner_document_id','advance_event_id']LOOP\n   IF jsonb_typeof(s->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe sumber DP tidak sesuai';END IF;\n  END LOOP;\n  source_ids:=ARRAY[lajur._id_penerimaan68(s->>'owner_document_id'),lajur._id_penerimaan68(s->>'advance_event_id')];\n  IF source_ids[1]=source_ids[2]OR source_ids&&ids THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas sumber DP bertabrakan';END IF;\n ELSE\n  IF NOT(i?&ARRAY['supplier_id','date','amount_minor','cash_account','reference','allocations'])OR i-ARRAY['supplier_id','date','amount_minor','cash_account','reference','allocations']::text[]<>'{}'::jsonb\n  OR jsonb_typeof(i->'supplier_id')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom pembayaran gabungan tidak sesuai';END IF;\n  IF lajur._id_penerimaan68(i->>'supplier_id')=ANY(ids)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pemasok bertabrakan';END IF;\n  IF jsonb_typeof(i->'allocations')IS DISTINCT FROM'array'OR jsonb_array_length(i->'allocations')NOT BETWEEN 1 AND 100 THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu sampai 100 tagihan';END IF;\n  FOR row IN SELECT value FROM jsonb_array_elements(i->'allocations')LOOP\n   IF jsonb_typeof(row)IS DISTINCT FROM'object'OR NOT(row?&ARRAY['source','amount_minor'])OR row-ARRAY['source','amount_minor']::text[]<>'{}'::jsonb\n   OR jsonb_typeof(row->'amount_minor')IS DISTINCT FROM'string'OR row->>'amount_minor'!~'^[1-9][0-9]{0,14}$'THEN\n    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi tagihan harus berjumlah positif';END IF;\n   amount:=(row->>'amount_minor')::numeric;\n   IF amount>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah alokasi melebihi batas';END IF;\n   total:=total+amount;\n   s:=row->'source';\n   IF jsonb_typeof(s)IS DISTINCT FROM'object'OR NOT(s?&ARRAY['scope','document_id','version_id','revision'])\n   OR s-ARRAY['scope','document_id','version_id','revision']::text[]<>'{}'::jsonb\n   OR s->>'scope'NOT IN('direct_goods','receipt_invoice','asset_purchase')\n   OR jsonb_typeof(s->'revision')IS DISTINCT FROM'number'OR s->>'revision'!~'^[1-9][0-9]{0,6}$'OR(s->>'revision')::integer>1000000 THEN\n    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi tagihan wajib eksplisit';END IF;\n   FOREACH k IN ARRAY ARRAY['scope','document_id','version_id']LOOP\n    IF jsonb_typeof(s->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe sumber tagihan tidak sesuai';END IF;\n   END LOOP;\n   source_ids:=ARRAY[lajur._id_penerimaan68(s->>'document_id'),lajur._id_penerimaan68(s->>'version_id')];\n   -- DirectGoods is immutable and may legitimately use the same document/version ID.\n   IF source_ids&&ids OR source_ids[1]=ANY(docs)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tagihan berulang atau identitas sumber bertabrakan';END IF;\n   docs:=array_append(docs,source_ids[1]);\n  END LOOP;\n END IF;\n FOREACH k IN ARRAY ARRAY['date','amount_minor','cash_account','reference']LOOP\n  IF jsonb_typeof(i->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe isian transaksi tidak sesuai';END IF;\n  PERFORM lajur._teks_penerimaan68(i->>k,240,true);\n END LOOP;\n IF i->>'date'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR NOT isfinite((i->>'date')::date)\n OR i->>'amount_minor'!~'^[1-9][0-9]{0,14}$'OR(i->>'amount_minor')::numeric>100000000000000 THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal transaksi tidak sah';END IF;\n IF p->>'kind'='batch_payment'AND total<>(i->>'amount_minor')::numeric THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total harus sama dengan seluruh alokasi tagihan';END IF;\n RETURN p;\nEND "},{"signature":"lajur._plan_supplier_money71(uuid,uuid,jsonb)","before":"8aac41cc3573a8dcc9444066f02ed60f7831b416c5a1525ef005c8403f55ae82","after":"36e13840e71bf79f17b615a3b28ee80f97253414f3df8121a8895b5aba8ecd73","body":"\nDECLARE p jsonb:=lajur._perintah_supplier_money71(p_raw);t uuid;a uuid;role_id oid;h lajur.dokumen_uang_pemasok71%ROWTYPE;\n prior lajur.versi_uang_pemasok71%ROWTYPE;old_leg lajur.leg_uang_pemasok71%ROWTYPE;\n input jsonb;old_input jsonb;periods jsonb;cash jsonb;source jsonb;facts jsonb;capacity jsonb;oldfacts jsonb;\n invoice_rows jsonb:='[]';invoice_effects jsonb:='[]';advance_effects jsonb:='[]';journal jsonb:='[]';inverse jsonb:='[]';cash_effects jsonb:='[]';\n supplier uuid;supplier_label text;day date;n bigint;old_amount bigint:=0;cash_delta numeric;old_per_invoice numeric;new_per_invoice numeric;\n before_value numeric;after_value numeric;old_paid numeric;after_paid numeric;entry record;doc uuid;account text;raw_source jsonb;\nBEGIN\n IF p_raw->>'kind'='direct_goods_allocation'THEN RETURN lajur._plan_alokasi_dp_barang_langsung77(p_t,p_actor,p_raw);END IF;\n\n IF p_raw->>'kind'='direct_goods_advance'THEN RETURN lajur._plan_dp_barang_langsung77(p_t,p_actor,p_raw);END IF;\n\n SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();\n IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t IS DISTINCT FROM(p->>'company_id')::uuid THEN RAISE NO_DATA_FOUND;END IF;\n doc:=(p->>'document_id')::uuid;\n SELECT *INTO h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,doc);\n SELECT *INTO prior FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;\n IF p->>'action'='create'THEN\n  IF h.id IS NOT NULL OR prior.id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; periksa hasil Simpan';END IF;\n ELSE\n  IF h.id IS NULL OR prior.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;\n  IF h.jenis IS DISTINCT FROM p->>'kind'OR prior.status<>'aktif'OR prior.revisi<>(p->>'revision')::integer THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Transaksi berubah atau sudah dihapus';END IF;\n  SELECT *INTO STRICT old_leg FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,prior.posting_id);\n  IF old_leg.asal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,asal_id)=(t,old_leg.id))THEN\n   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal transaksi aktif tidak sesuai';END IF;\n  old_amount:=old_leg.jumlah;old_input:=prior.payload->'input';\n  PERFORM lajur._periode_penerimaan68(t,old_leg.tanggal);\n  SELECT coalesce(jsonb_agg(jsonb_build_object('account',b.akun,'label',r.nama,'debit_minor',b.kredit::text,'credit_minor',b.debit::text)ORDER BY b.urutan),'[]')INTO inverse\n  FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)\n  WHERE(b.perusahaan_id,b.jurnal_id)=(t,old_leg.jurnal_id);\n  IF jsonb_array_length(inverse)NOT BETWEEN 2 AND 50 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal asal tidak lengkap';END IF;\n END IF;\n input:=CASE WHEN p->>'action'='delete'THEN old_input ELSE p->'input'END;\n day:=(input->>'date')::date;n:=(input->>'amount_minor')::bigint;\n IF day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tidak boleh di masa depan';END IF;\n IF prior.id IS NOT NULL AND day<>prior.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi memakai tanggal asal; periode tidak digeser';END IF;\n periods:=lajur._periode_penerimaan68(t,day);\n IF p->>'action'<>'delete'THEN cash:=lajur._rekening_pembayaran27(t,input->>'cash_account','kas');END IF;\n IF p->>'kind'='advance_refund'THEN\n  IF prior.id IS NOT NULL AND input->'source'IS DISTINCT FROM old_input->'source'THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi refund tetap memakai DP asal';END IF;\n  source:=lajur._sumber_refund71(t,input->'source');\n  capacity:=lajur._sumber_refund71(t,input->'source',old_leg.id);\n  supplier:=(source->>'supplier_id')::uuid;supplier_label:=source->>'supplier_label';\n  IF day<(source->>'date')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal refund mendahului DP';END IF;\n  IF p->>'action'<>'delete'AND n>(capacity->>'remaining_minor')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Refund melebihi sisa DP sumber';END IF;\n  before_value:=(source->>'remaining_minor')::numeric;after_value:=before_value+old_amount-CASE WHEN p->>'action'='delete'THEN 0 ELSE n END;\n  IF after_value<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa DP negatif';END IF;\n  advance_effects:=jsonb_build_array(jsonb_build_object('source',input->'source','number',source->>'number','before_minor',before_value::bigint::text,'after_minor',after_value::bigint::text));\n  account:=source->>'account';\n  IF p->>'action'<>'delete'THEN\n   IF NOT lajur._akun_aset_nonkas62(t,account)OR account=input->>'cash_account'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun DP sumber tidak dapat diposting';END IF;\n   journal:=jsonb_build_array(jsonb_build_object('account',input->>'cash_account','label',cash->>'nama','debit_minor',n::text,'credit_minor','0'),\n    jsonb_build_object('account',account,'label',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,account)),'debit_minor','0','credit_minor',n::text));\n  END IF;\n ELSE\n  supplier:=(input->>'supplier_id')::uuid;\n  SELECT nama INTO STRICT supplier_label FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)AND'pemasok'=ANY(tipe);\n  FOR entry IN SELECT source_ref,coalesce(sum(new_amount),0)new_amount FROM(\n   SELECT x->'source' AS source_ref,(x->>'amount_minor')::numeric AS new_amount FROM jsonb_array_elements(CASE WHEN p->>'action'='delete'THEN'[]'::jsonb ELSE input->'allocations'END)x\n   UNION ALL SELECT x.sumber,0::numeric FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,old_leg.id)\n  )u GROUP BY source_ref ORDER BY source_ref->>'document_id'LOOP\n   facts:=lajur._sumber_invoice_supplier71(t,entry.source_ref);\n   IF(facts->>'supplier_id')::uuid<>supplier THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Seluruh tagihan harus milik pemasok yang sama';END IF;\n   IF day<(facts->>'date')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pembayaran mendahului tagihan';END IF;\n   SELECT coalesce(sum(x.jumlah::numeric),0)INTO old_per_invoice FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id,x.tagihan_id)=(t,old_leg.id,(entry.source_ref->>'document_id')::uuid);\n   new_per_invoice:=entry.new_amount;before_value:=(facts->>'remaining_minor')::numeric;\n   IF new_per_invoice>before_value+old_per_invoice THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa salah satu tagihan';END IF;\n   after_value:=before_value+old_per_invoice-new_per_invoice;old_paid:=(facts->>'paid_minor')::numeric;after_paid:=old_paid-old_per_invoice+new_per_invoice;\n   IF after_value<0 OR after_paid<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo pembayaran tidak sesuai';END IF;\n   invoice_effects:=invoice_effects||jsonb_build_array(jsonb_build_object('source',entry.source_ref,'number',facts->>'number',\n    'account',jsonb_build_object('value',facts->>'account','label',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,facts->>'account'))),\n    'before_minor',before_value::bigint::text,'after_minor',after_value::bigint::text,'applied_before_minor',old_per_invoice::bigint::text,'applied_after_minor',new_per_invoice::bigint::text));\n   IF new_per_invoice>0 THEN\n    IF NOT lajur.akun_biaya_terutang_sesuai(t,facts->>'account','utang')OR facts->>'account'=input->>'cash_account'THEN\n     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang sumber tidak dapat diposting';END IF;\n    invoice_rows:=invoice_rows||jsonb_build_array(jsonb_build_object('source',entry.source_ref,'amount_minor',new_per_invoice::bigint::text,'account',facts->>'account','facts',facts));\n   END IF;\n  END LOOP;\n  IF p->>'action'<>'delete'THEN\n   SELECT coalesce(jsonb_agg(jsonb_build_object('account',code,'label',label,'debit_minor',amount::bigint::text,'credit_minor','0')ORDER BY code),'[]')INTO journal\n   FROM(SELECT x->>'account'code,r.nama label,sum((x->>'amount_minor')::numeric)amount FROM jsonb_array_elements(invoice_rows)x\n    JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,x->>'account')GROUP BY x->>'account',r.nama)g;\n   IF jsonb_array_length(journal)>49 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satu pembayaran maksimal 49 akun utang berbeda';END IF;\n   journal:=journal||jsonb_build_array(jsonb_build_object('account',input->>'cash_account','label',cash->>'nama','debit_minor','0','credit_minor',n::text));\n  END IF;\n END IF;\n IF h.id IS NOT NULL AND h.pemasok_id<>supplier THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi tidak memindahkan pemasok';END IF;\n -- Bank effects retain account detail even when aggregate cash change is zero.\n SELECT coalesce(jsonb_agg(jsonb_build_object('account',jsonb_build_object('value',code,'label',label),'change_minor',delta::bigint::text)ORDER BY code),'[]'),coalesce(sum(delta),0)\n INTO cash_effects,cash_delta FROM(\n  SELECT code,r.nama label,sum(amount)delta FROM(\n   SELECT old_leg.akun_kas code,CASE WHEN p->>'kind'='advance_refund'THEN-old_amount::numeric ELSE old_amount::numeric END amount WHERE old_leg.id IS NOT NULL\n   UNION ALL SELECT input->>'cash_account',CASE WHEN p->>'kind'='advance_refund'THEN n::numeric ELSE-n::numeric END WHERE p->>'action'<>'delete'\n  )raw JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,raw.code)GROUP BY code,r.nama\n )effects;\n RETURN jsonb_build_object('command',p-'fingerprint','company_id',t,'actor_id',a,'principal_oid',role_id,'prior',to_jsonb(prior),'old_leg',to_jsonb(old_leg),\n 'input',input,'source',source,'invoice_rows',invoice_rows,'periods',periods,'date',day,'amount_minor',n::text,'supplier_id',supplier,\n 'preview',jsonb_build_object('kind',p->>'kind','action',p->>'action','date',day,'supplier',jsonb_build_object('value',supplier,'label',supplier_label),\n 'amount_minor',n::text,'cash_change_minor',cash_delta::bigint::text,'cash_effects',cash_effects,'advance_effects',advance_effects,'invoice_effects',invoice_effects,\n 'journal',journal,'reversal_journal',inverse,'message',CASE p->>'kind'WHEN'advance_refund'THEN'Refund menambah kas/bank dan mengurangi sisa DP; utang serta persediaan tidak berubah.'\n ELSE'Satu pembayaran mengurangi utang tiap tagihan dan kas/bank satu kali; DP serta persediaan tidak berubah.'END));\nEND "},{"signature":"lajur._apply_supplier_money71(uuid,uuid,jsonb)","before":"74c8ab98f37f527e9fc352f7a178a4c2a0e1d3759176471135913a2b723ea30b","after":"4fdf1e54fbc02a6957ff97f5a4d0ae4ff21ca1de6c6232778c8d1a1704a2fa19","body":"\nDECLARE p jsonb:=lajur._perintah_supplier_money71(p_raw);t uuid;a uuid;role_id oid;key uuid:=(p->>'request_id')::uuid;\n event uuid:=(p->>'event_id')::uuid;doc uuid:=(p->>'document_id')::uuid;post_id uuid;inverse_id uuid;post_key uuid;inverse_key uuid;\n keys uuid[];new_ids uuid[];known jsonb;prior lajur.versi_uang_pemasok71%ROWTYPE;h lajur.dokumen_uang_pemasok71%ROWTYPE;\n old_leg lajur.leg_uang_pemasok71%ROWTYPE;input jsonb;old_input jsonb;source_refs jsonb;link jsonb;invoice_ids uuid[];po_ids uuid[];\n po uuid;invoice uuid;scope text;source_owner uuid;supplier uuid;plan jsonb;lines jsonb;n bigint;day date;revision integer;yr integer;seq bigint;number text;\n old_allocation lajur.alokasi_bayar_pemasok71%ROWTYPE;row jsonb;allocation_id uuid;code text;new_post uuid;new_inverse uuid;\nBEGIN\n IF p_raw->>'kind'='direct_goods_allocation'THEN RETURN lajur._apply_alokasi_dp_barang_langsung77(p_t,p_actor,p_raw);END IF;\n\n IF p_raw->>'kind'='direct_goods_advance'THEN RETURN lajur._apply_dp_barang_langsung77(p_t,p_actor,p_raw);END IF;\n\n IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN\n  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan transaksi READ COMMITTED baru';END IF;\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();\n IF(t,a)IS DISTINCT FROM(p_t,p_actor)OR t IS DISTINCT FROM(p->>'company_id')::uuid THEN RAISE NO_DATA_FOUND;END IF;\n IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak terbaru sebelum Simpan';END IF;\n post_id:=lajur._kunci_anak_pembelian65(event,doc,'posting71');inverse_id:=lajur._kunci_anak_pembelian65(event,doc,'inverse71');\n post_key:=lajur._kunci_anak_pembelian65(key,event,'posting71');inverse_key:=lajur._kunci_anak_pembelian65(key,event,'inverse71');keys:=ARRAY[key,post_key,inverse_key];\n IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR post_id=inverse_id OR post_id IN(doc,event)OR inverse_id IN(doc,event)THEN\n  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak uang pemasok bertabrakan';END IF;\n PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);\n known:=lajur._status_supplier_money71(t,a,role_id,key,p);\n IF known IS NOT NULL THEN\n  IF known->>'state'='cancelled'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup tanpa posting';END IF;\n  RETURN known;\n END IF;\n PERFORM lajur.validasi_request_stok26(t,keys);\n IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71',p,event)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai jalur lain';END IF;\n -- Parent lock serializes its versions. Canonical PO/source locks below make\n -- old65/70 allocation, payment27 and invoice correction races see one balance.\n PERFORM pg_advisory_xact_lock(hashtextextended('lajur/uang-pemasok71/'||t::text||'/'||doc::text,0));\n SELECT *INTO prior FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;\n IF p->>'action'<>'create'AND prior.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;\n IF prior.id IS NOT NULL AND(p->>'action'='create'OR prior.jenis IS DISTINCT FROM p->>'kind'\n  OR prior.status<>'aktif'OR prior.revisi<>(p->>'revision')::integer)THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Transaksi berubah atau sudah dihapus';END IF;\n IF prior.id IS NOT NULL THEN\n  SELECT *INTO old_leg FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,prior.posting_id);old_input:=prior.payload->'input';\n END IF;\n input:=CASE WHEN p->>'action'='delete'THEN old_input ELSE p->'input'END;\n IF p->>'kind'='advance_refund'THEN\n  scope:=input->'source'->>'scope';source_owner:=(input->'source'->>'owner_document_id')::uuid;\n  IF scope='legacy_acquisition'THEN\n   PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n   PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source_owner::text,0));\n   PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,source_owner)FOR UPDATE;\n  ELSE\n   PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||source_owner::text,0));\n  END IF;\n  supplier:=(lajur._sumber_refund71(t,input->'source')->>'supplier_id')::uuid;invoice_ids:=ARRAY[]::uuid[];\n ELSE\n  supplier:=(input->>'supplier_id')::uuid;\n  SELECT coalesce(jsonb_agg(DISTINCT source),'[]')INTO source_refs FROM(\n   SELECT x->'source'AS source FROM jsonb_array_elements(coalesce(input->'allocations','[]'))x\n   UNION ALL SELECT x.sumber FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,old_leg.id)\n  )refs;\n  SELECT coalesce(array_agg(DISTINCT(source->>'document_id')::uuid ORDER BY(source->>'document_id')::uuid),ARRAY[]::uuid[])INTO invoice_ids FROM jsonb_array_elements(source_refs)source;\n  -- Acquire ALL owner POs in a stable order before any receipt/document lock.\n  -- Ordering invoice IDs alone can invert PO order for invoices from two POs.\n  SELECT coalesce(array_agg(DISTINCT owner_id ORDER BY owner_id),ARRAY[]::uuid[])INTO po_ids FROM(\n   SELECT r.id owner_id FROM lajur.tagihan_pembelian65 r WHERE r.perusahaan_id=t AND r.id=ANY(invoice_ids)AND r.jenis='aset'\n   UNION ALL SELECT r.pesanan_id FROM lajur.tagihan_pembelian65 z JOIN lajur.dokumen_penyelesaian69 invoice_header ON(invoice_header.perusahaan_id,invoice_header.id)=(z.perusahaan_id,z.id)\n    JOIN lajur.penerimaan_barang68 r ON(r.perusahaan_id,r.id)=(invoice_header.perusahaan_id,invoice_header.penerimaan_id)\n    WHERE z.perusahaan_id=t AND z.id=ANY(invoice_ids)AND z.jenis='penerimaan'\n  )owners;\n  FOREACH po IN ARRAY po_ids LOOP PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||po::text,0));END LOOP;\n  FOREACH invoice IN ARRAY invoice_ids LOOP PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,invoice);END LOOP;\n END IF;\n new_ids:=array_remove(ARRAY[event,post_id,inverse_id,CASE WHEN p->>'action'='create'THEN doc END],NULL);\n IF p->>'kind'='batch_payment'THEN\n  FOREACH invoice IN ARRAY invoice_ids LOOP\n   new_ids:=new_ids||ARRAY[lajur._kunci_anak_pembelian65(post_id,invoice,'invoice71'),lajur._kunci_anak_pembelian65(inverse_id,invoice,'invoice71')];\n  END LOOP;\n END IF;\n IF(SELECT count(DISTINCT x)FROM unnest(new_ids)x)<>cardinality(new_ids)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas alokasi bertabrakan';END IF;\n PERFORM lajur.kunci_dokumen_stok26(t,new_ids,invoice_ids||CASE WHEN p->>'action'='create'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END);\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)FOR SHARE;\n plan:=lajur._plan_supplier_money71(t,a,p);\n IF encode(sha256(convert_to(plan::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, saldo atau periode berubah. Periksa dampak terbaru; isian tetap';END IF;\n n:=(plan->>'amount_minor')::bigint;day:=(plan->>'date')::date;revision:=(p->>'revision')::integer+1;\n SELECT *INTO h FROM lajur.dokumen_uang_pemasok71 WHERE(perusahaan_id,id)=(t,doc);\n IF h.id IS NULL THEN\n  yr:=extract(year FROM day)::integer;\n  INSERT INTO lajur.nomor_uang_pemasok71 AS c VALUES(t,p->>'kind',yr,1)ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;\n  number:=CASE p->>'kind'WHEN'advance_refund'THEN'RDP'ELSE'PGP'END||'-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');\n  INSERT INTO lajur.dokumen_uang_pemasok71 VALUES(t,doc,p->>'kind',supplier,yr,seq,number);\n ELSE number:=h.nomor;END IF;\n IF prior.id IS NOT NULL THEN\n  PERFORM lajur.balik_jurnal_berjejak(old_leg.jurnal_id,inverse_id,inverse_key,old_leg.tanggal,'Pembalik '||number||' \u00b7 '||(p->>'reason'));\n  new_inverse:=inverse_id;\n END IF;\n IF p->>'action'<>'delete'THEN\n  SELECT jsonb_agg(jsonb_build_object('akun',x->>'account','debit',(x->>'debit_minor')::bigint,'kredit',(x->>'credit_minor')::bigint)ORDER BY ord)INTO lines\n  FROM jsonb_array_elements(plan->'preview'->'journal')WITH ORDINALITY rows(x,ord);\n  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(post_id,t,a,number||' \u00b7 '||(input->>'reference'),lines);\n  PERFORM lajur.posting_draf(post_id,1,day,post_key);new_post:=post_id;\n END IF;\n INSERT INTO lajur.versi_uang_pemasok71(perusahaan_id,dokumen_id,jenis,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,\n aksi,status,tanggal,jumlah,posting_id,pembalik_id,payload,snapshot)\n VALUES(t,doc,p->>'kind',revision,event,prior.id,key,a,session_user::name,role_id,p->>'action',CASE WHEN p->>'action'='delete'THEN'dihapus'ELSE'aktif'END,day,n,new_post,new_inverse,p,plan);\n IF new_inverse IS NOT NULL THEN\n  INSERT INTO lajur.leg_uang_pemasok71(perusahaan_id,id,dokumen_id,versi_id,jenis,asal_id,tanggal,jumlah,akun_kas,dp_scope,dp_owner,dp_event,akun_dp,jurnal_id,permintaan_id,pengguna_id)\n  VALUES(t,inverse_id,doc,event,p->>'kind',old_leg.id,old_leg.tanggal,old_leg.jumlah,old_leg.akun_kas,old_leg.dp_scope,old_leg.dp_owner,old_leg.dp_event,old_leg.akun_dp,inverse_id,inverse_key,a);\n  FOR old_allocation IN SELECT *FROM lajur.alokasi_bayar_pemasok71 WHERE(perusahaan_id,leg_id)=(t,old_leg.id)ORDER BY tagihan_id LOOP\n   allocation_id:=lajur._kunci_anak_pembelian65(inverse_id,old_allocation.tagihan_id,'invoice71');\n   INSERT INTO lajur.alokasi_bayar_pemasok71 VALUES(t,inverse_id,allocation_id,old_allocation.id,old_allocation.tagihan_id,old_allocation.sumber,old_allocation.akun_utang,old_allocation.jumlah);\n  END LOOP;\n END IF;\n IF new_post IS NOT NULL THEN\n  INSERT INTO lajur.leg_uang_pemasok71(perusahaan_id,id,dokumen_id,versi_id,jenis,tanggal,jumlah,akun_kas,dp_scope,dp_owner,dp_event,akun_dp,jurnal_id,permintaan_id,pengguna_id)\n  VALUES(t,post_id,doc,event,p->>'kind',day,n,input->>'cash_account',CASE WHEN p->>'kind'='advance_refund'THEN input->'source'->>'scope'END,\n   CASE WHEN p->>'kind'='advance_refund'THEN(input->'source'->>'owner_document_id')::uuid END,\n   CASE WHEN p->>'kind'='advance_refund'THEN(input->'source'->>'advance_event_id')::uuid END,\n   CASE WHEN p->>'kind'='advance_refund'THEN plan->'source'->>'account'END,post_id,post_key,a);\n  IF p->>'kind'='batch_payment'THEN\n   FOR row IN SELECT value FROM jsonb_array_elements(plan->'invoice_rows')LOOP\n    allocation_id:=lajur._kunci_anak_pembelian65(post_id,(row->'source'->>'document_id')::uuid,'invoice71');\n    INSERT INTO lajur.alokasi_bayar_pemasok71 VALUES(t,post_id,allocation_id,NULL,(row->'source'->>'document_id')::uuid,row->'source',row->>'account',(row->>'amount_minor')::bigint);\n   END LOOP;\n  END IF;\n END IF;\n RETURN jsonb_build_object('document_id',doc,'event_id',event,'revision',revision,'number',number,'replayed',false);\nEND "},{"signature":"lajur._jaga_leg_supplier_money71(uuid,uuid)","before":"9e1461e2143547b88175778c73c4a015cb2f95534a8060437fb354c71b585b18","after":"b9f975796c262279e3f793fa13e070f51d97919babc34ae425858b65a8e11ec3","body":"\nDECLARE e lajur.leg_uang_pemasok71%ROWTYPE;v lajur.versi_uang_pemasok71%ROWTYPE;old lajur.leg_uang_pemasok71%ROWTYPE;\n j lajur.jurnal%ROWTYPE;expected jsonb;actual jsonb;n numeric;links jsonb;expected_links jsonb;input jsonb;\nBEGIN\n SELECT *INTO STRICT e FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,leg);\n IF e.jenis='direct_goods_allocation'THEN PERFORM lajur._jaga_alokasi_dp_barang_langsung77(t,leg);END IF;\n IF e.jenis='direct_goods_advance'THEN PERFORM lajur._jaga_dp_barang_langsung77(t,leg);RETURN;END IF;\n SELECT *INTO STRICT v FROM lajur.versi_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.versi_id);\n IF e.dokumen_id<>v.dokumen_id OR e.jenis<>v.jenis OR e.pengguna_id<>v.pengguna_id\n OR(e.asal_id IS NULL AND v.posting_id IS DISTINCT FROM e.id)OR(e.asal_id IS NOT NULL AND v.pembalik_id IS DISTINCT FROM e.id)THEN\n  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki keuangan dan versi dokumen tidak sesuai';END IF;\n SELECT *INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,e.jurnal_id);\n IF(j.permintaan_id,j.diposting_oleh,j.tanggal,j.draf_id,j.revisi_draf)IS DISTINCT FROM(e.permintaan_id,e.pengguna_id,e.tanggal,e.id,1)\n OR NOT EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,j.id,e.pengguna_id))THEN\n  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal atau audit kaki keuangan tidak sesuai';END IF;\n SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);\n IF e.asal_id IS NOT NULL THEN\n  SELECT *INTO STRICT old FROM lajur.leg_uang_pemasok71 WHERE(perusahaan_id,id)=(t,e.asal_id);\n  IF old.asal_id IS NOT NULL OR(old.dokumen_id,old.jenis,old.tanggal,old.jumlah,old.akun_kas,old.dp_scope,old.dp_owner,old.dp_event,old.akun_dp)\n   IS DISTINCT FROM(e.dokumen_id,e.jenis,e.tanggal,e.jumlah,e.akun_kas,e.dp_scope,e.dp_owner,e.dp_event,e.akun_dp)THEN\n   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki pembalik tidak sesuai transaksi asal';END IF;\n  SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit)ORDER BY urutan)INTO expected FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,old.jurnal_id);\n ELSE\n  input:=v.snapshot->'input';\n  IF(e.tanggal,e.jumlah,e.akun_kas)IS DISTINCT FROM((input->>'date')::date,(input->>'amount_minor')::bigint,input->>'cash_account')THEN\n   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai kaki keuangan tidak sesuai pratinjau';END IF;\n  SELECT jsonb_agg(jsonb_build_array(x->>'account',(x->>'debit_minor')::bigint,(x->>'credit_minor')::bigint)ORDER BY ord)INTO expected\n  FROM jsonb_array_elements(v.snapshot->'preview'->'journal')WITH ORDINALITY rows(x,ord);\n  IF e.jenis='advance_refund'AND(e.dp_scope,e.dp_owner,e.dp_event,e.akun_dp)IS DISTINCT FROM\n   (input->'source'->>'scope',(input->'source'->>'owner_document_id')::uuid,(input->'source'->>'advance_event_id')::uuid,v.snapshot->'source'->>'account')THEN\n   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund tidak sesuai DP dan akun sumber';END IF;\n END IF;\n IF expected IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal keuangan tidak sesuai snapshot kanonis';END IF;\n SELECT coalesce(sum(x.jumlah::numeric),0),coalesce(jsonb_agg(jsonb_build_array(x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)ORDER BY x.tagihan_id),'[]')INTO n,links\n FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,e.id);\n IF e.jenis='advance_refund'THEN\n  IF n<>0 OR links<>'[]'::jsonb THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund tidak boleh memiliki alokasi tagihan';END IF;\n ELSE\n  IF n<>e.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Total alokasi berbeda dari pembayaran';END IF;\n  IF e.asal_id IS NOT NULL THEN\n   SELECT coalesce(jsonb_agg(jsonb_build_array(x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)ORDER BY x.tagihan_id),'[]')INTO expected_links\n   FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.leg_id)=(t,e.asal_id);\n   IF EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 x LEFT JOIN lajur.alokasi_bayar_pemasok71 b ON(b.perusahaan_id,b.id)=(x.perusahaan_id,x.asal_id)\n    WHERE(x.perusahaan_id,x.leg_id)=(t,e.id)AND(b.id IS NULL OR b.leg_id<>e.asal_id OR(b.tagihan_id,b.sumber,b.akun_utang,b.jumlah)IS DISTINCT FROM(x.tagihan_id,x.sumber,x.akun_utang,x.jumlah)))THEN\n    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi pembalik tidak sesuai sumber';END IF;\n  ELSE\n   SELECT coalesce(jsonb_agg(jsonb_build_array((x->'source'->>'document_id')::uuid,x->'source',x->>'account',(x->>'amount_minor')::bigint)ORDER BY x->'source'->>'document_id'),'[]')INTO expected_links\n   FROM jsonb_array_elements(v.snapshot->'invoice_rows')x;\n  END IF;\n  IF links IS DISTINCT FROM expected_links THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi pembayaran tidak sesuai snapshot';END IF;\n END IF;\nEND "},{"signature":"lajur._sumber_nomor_jurnal_inti72_73(uuid,uuid)","before":"6a8d937c37571af7f4333c3fb9d00e04361b47d8feb9d4c5f0d294e7e28c2ef2","after":"810647605106d0391f818cbc50bba52b9e5cfbef74310223bad27710d66fdf24","body":"\nDECLARE old_source record;current_leg lajur.leg_uang_pemasok71%ROWTYPE;origin_journal uuid;\nBEGIN\n SELECT *INTO STRICT old_source FROM lajur._sumber_nomor_jurnal_inti70_71(p_perusahaan,p_jurnal);\n SELECT e.*INTO current_leg FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal);\n IF NOT FOUND THEN RETURN QUERY SELECT old_source.mesin,old_source.peristiwa_id,old_source.kaki,old_source.asal_jurnal;RETURN;END IF;\n IF old_source.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal mempunyai lebih dari satu sumber bisnis';END IF;\n IF current_leg.asal_id IS NOT NULL THEN\n  SELECT e.jurnal_id INTO STRICT origin_journal FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.id)=(p_perusahaan,current_leg.asal_id);\n END IF;\n RETURN QUERY SELECT CASE current_leg.jenis WHEN'advance_refund'THEN'RDP'WHEN'direct_goods_advance'THEN'DPA'WHEN'direct_goods_allocation'THEN'AAP'ELSE'BPB'END,current_leg.versi_id,\n  CASE WHEN current_leg.asal_id IS NULL THEN'catat'ELSE'balik'END,origin_journal;\nEND "},{"signature":"lajur._sumber_tagihan_pembelian65(uuid,uuid)","before":"35c90341cd3ab3b51ac3f00cf39ce1e4b7df16f6f3c0a3a80f9da1361b5310b3","after":"e7eac976840919e4557e05c319b7b2ba0fb5d6bfec241b54892686e5fb96dc22","body":"DECLARE h record;allocation record;BEGIN\n SELECT *INTO STRICT h FROM lajur._sumber_tagihan_inti69_70(p_t,p_tagihan);\n IF EXISTS(SELECT FROM lajur.tagihan_pembelian65 stock_source WHERE(stock_source.perusahaan_id,stock_source.id,stock_source.jenis)=(p_t,p_tagihan,'stok'))THEN\n  SELECT *INTO STRICT allocation FROM lajur._alokasi_dp_barang_langsung77(p_t,p_tagihan,NULL);\n  h.alokasi_dp:=h.alokasi_dp+allocation.jumlah;\n  h.snapshot:=h.snapshot||jsonb_build_object('direct_goods_advance77',\n   jsonb_build_object('allocated_minor',allocation.jumlah::text,'allocation_history',allocation.histori));\n END IF;\n\n IF NOT EXISTS(SELECT FROM lajur.dokumen_penyelesaian69 d WHERE(d.perusahaan_id,d.id,d.jenis)=(p_t,p_tagihan,'invoice'))THEN\n  RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,h.snapshot,h.alokasi_dp;RETURN;END IF;\n SELECT *INTO STRICT allocation FROM lajur._alokasi_tagihan70(p_t,p_tagihan);\n RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,\n  jsonb_set(h.snapshot,'{sumber_tagihan65}',h.snapshot->'sumber_tagihan65'||jsonb_build_object('alokasi_dp',allocation.jumlah,'histori_alokasi',allocation.histori)),allocation.jumlah;\nEND "}]$payload338$::jsonb)LOOP
  f:=to_regprocedure(c->>'signature');
  IF f IS NULL THEN RAISE EXCEPTION 'Missing exact producer predecessor: %',c->>'signature';END IF;
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs FROM pg_proc p WHERE oid=f;
  IF encode(sha256(convert_to(src,'UTF8')),'hex')IS DISTINCT FROM c->>'before'THEN
   RAISE EXCEPTION 'Producer source mismatch: %',c->>'signature';END IF;
  EXECUTE replace(definition,src,c->>'body');
  SELECT to_jsonb(p)-'prosrc' INTO STRICT after_attrs FROM pg_proc p WHERE oid=f;
  IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Producer attributes/OID/ACL changed';END IF;
 END LOOP;
END $bind338$;

DO $constraints338$
DECLARE c jsonb;definition text;rel regclass;
BEGIN
 FOR c IN SELECT *FROM jsonb_array_elements($constraints_payload338$[{"table":"nomor_uang_pemasok71","name":"nomor_uang_pemasok71_jenis_check","before":"CHECK ((jenis = ANY (ARRAY['advance_refund'::text, 'batch_payment'::text])))","definition":"CHECK (((jenis = ANY (ARRAY['advance_refund'::text, 'batch_payment'::text])) OR (jenis='direct_goods_advance')) OR (jenis='direct_goods_allocation'))"},{"table":"dokumen_uang_pemasok71","name":"dokumen_uang_pemasok71_jenis_check","before":"CHECK ((jenis = ANY (ARRAY['advance_refund'::text, 'batch_payment'::text])))","definition":"CHECK (((jenis = ANY (ARRAY['advance_refund'::text, 'batch_payment'::text])) OR (jenis='direct_goods_advance')) OR (jenis='direct_goods_allocation'))"},{"table":"dokumen_uang_pemasok71","name":"dokumen_uang_pemasok71_nomor_check","before":"CHECK ((nomor ~ '^(RDP|PGP)-[0-9]{4}-[0-9]{6,}$'::text))","definition":"CHECK (((nomor ~ '^(RDP|PGP)-[0-9]{4}-[0-9]{6,}$'::text) OR (jenis='direct_goods_advance' AND nomor~'^DPB-[0-9]{4}-[0-9]{6,}$')) OR (jenis='direct_goods_allocation' AND nomor~'^ADB-[0-9]{4}-[0-9]{6,}$'))"},{"table":"leg_uang_pemasok71","name":"leg_uang_pemasok71_jenis_check","before":"CHECK ((jenis = ANY (ARRAY['advance_refund'::text, 'batch_payment'::text])))","definition":"CHECK (((jenis = ANY (ARRAY['advance_refund'::text, 'batch_payment'::text])) OR (jenis='direct_goods_advance')) OR (jenis='direct_goods_allocation'))"},{"table":"leg_uang_pemasok71","name":"leg_uang_pemasok71_check2","before":"CHECK ((((jenis = 'advance_refund'::text) AND (dp_scope = ANY (ARRAY['goods_order'::text, 'asset_purchase'::text, 'legacy_acquisition'::text])) AND (num_nonnulls(dp_scope, dp_owner, dp_event, akun_dp) = 4) AND (akun_dp <> akun_kas)) OR ((jenis = 'batch_payment'::text) AND (num_nonnulls(dp_scope, dp_owner, dp_event, akun_dp) = 0))))","definition":"CHECK (((jenis = 'advance_refund'::text AND (dp_scope = ANY (ARRAY['goods_order'::text, 'asset_purchase'::text, 'legacy_acquisition'::text])) AND num_nonnulls(dp_scope, dp_owner, dp_event, akun_dp) = 4 AND akun_dp <> akun_kas OR jenis = 'batch_payment'::text AND num_nonnulls(dp_scope, dp_owner, dp_event, akun_dp) = 0) OR (jenis='direct_goods_advance' AND akun_dp IS NOT NULL AND akun_dp<>akun_kas AND num_nonnulls(dp_scope,dp_owner,dp_event)=0)) OR (jenis='direct_goods_allocation' AND akun_kas IS NULL AND dp_scope='direct_goods_advance' AND dp_owner IS NOT NULL AND dp_event IS NOT NULL AND akun_dp IS NOT NULL))"}]$constraints_payload338$::jsonb)LOOP
  rel:=to_regclass('lajur.'||(c->>'table'));
  SELECT pg_get_constraintdef(oid)INTO STRICT definition FROM pg_constraint
  WHERE conrelid=rel AND conname=c->>'name' AND contype='c' AND convalidated;
  IF definition IS DISTINCT FROM c->>'before'THEN
   RAISE EXCEPTION 'Producer constraint mismatch: %.%',c->>'table',c->>'name';END IF;
  -- Transactional schema change only after scoped review. Old data not changed.
  EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I',rel,c->>'name');
  EXECUTE format('ALTER TABLE %s ADD CONSTRAINT %I %s',rel,c->>'name',c->>'definition');
 END LOOP;
END $constraints338$;

-- NULL cash is meaningful only for the new non-cash allocation. Preserve the
-- old NOT NULL rule for every old kind and for paid advances.
ALTER TABLE lajur.leg_uang_pemasok71 ADD CONSTRAINT bentuk_kas_dp_langsung77 CHECK(
 (jenis='direct_goods_allocation' AND akun_kas IS NULL)
 OR (jenis<>'direct_goods_allocation' AND akun_kas IS NOT NULL));
ALTER TABLE lajur.leg_uang_pemasok71 ALTER COLUMN akun_kas DROP NOT NULL;
