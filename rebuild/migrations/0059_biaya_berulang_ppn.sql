-- Recurring-expense VAT successor. Apply atomically after exact schema58.
-- Never edit source58/history. No business grants, new ledger, inferred credit,
-- fake tax invoice, or execution-day tax lookup. Existing reference is copied.
DO $prerequisite59$
BEGIN
 IF current_user<>'lajur_pilot_owner'
 OR(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0058_biaya_berulang')
   IS DISTINCT FROM'f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'
 OR to_regprocedure('lajur._isian_biaya_berulang58(jsonb,date)')IS NULL
 OR to_regprocedure('lajur._snapshot_biaya_berulang58(lajur.jadwal_biaya_berulang58,integer,date,uuid,name,oid,jsonb,jsonb)')IS NULL THEN
 RAISE EXCEPTION 'Prasyarat Biaya Berulang58 tidak sesuai';END IF;
END $prerequisite59$;

CREATE FUNCTION lajur._item_dasar_biaya_berulang59(p_item jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE i jsonb;rows jsonb:='[]';BEGIN
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  rows:=rows||jsonb_build_array((i-ARRAY['pajak_id','kredit_ppn']::text[])||jsonb_build_object('mode_pajak','tanpa_pajak'));
 END LOOP;
 RETURN rows;
END $$;

CREATE FUNCTION lajur._normalisasi_biaya_berulang59(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE base jsonb;rows jsonb:='[]';i jsonb;n integer:=0;pid uuid;vat boolean:=false;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>131072
 OR jsonb_typeof(p->'kontrak')IS DISTINCT FROM'number'OR p->>'kontrak'IS DISTINCT FROM'59'
 OR NOT(p?&ARRAY['kontrak','mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item'])
 OR p-ARRAY['kontrak','mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item']::text[]<>'{}'
 OR jsonb_typeof(p->'item')IS DISTINCT FROM'array'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kontrak PPN Biaya Berulang tidak valid';END IF;
 IF jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi 1 sampai 40 item Biaya Berulang';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF jsonb_typeof(i)IS DISTINCT FROM'object'OR jsonb_typeof(i->'mode_pajak')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian PPN item Biaya Berulang tidak valid';END IF;
  IF i->>'mode_pajak'='tanpa_pajak'THEN
   IF i?'pajak_id'OR i?'kredit_ppn'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kosongkan pengaturan PPN pada item tanpa pajak';END IF;
  ELSIF i->>'mode_pajak'IN('termasuk','belum_termasuk')THEN
   IF jsonb_typeof(i->'pajak_id')IS DISTINCT FROM'string'OR jsonb_typeof(i->'kredit_ppn')IS DISTINCT FROM'string'
   OR i->>'kredit_ppn'NOT IN('masukan','beban')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog dan pencatatan PPN setiap item';END IF;
   pid:=(i->>'pajak_id')::uuid;
   IF pid IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN item';END IF;
   vat:=true;
  ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih perlakuan PPN item';END IF;
 END LOOP;
 -- The untouched58 path validates all common fields and returns their exact
 -- legacy representation; removing the tag prevents recursive59 dispatch.
 base:=lajur.normalisasi_biaya_berulang58((p-'kontrak')||jsonb_build_object('item',lajur._item_dasar_biaya_berulang59(p->'item')));
 IF NOT vat OR base->>'referensi'=''THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi referensi/keterangan untuk Biaya Berulang dengan PPN';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF i->>'mode_pajak'='tanpa_pajak'THEN rows:=rows||jsonb_build_array(base->'item'->n);
  ELSE
   rows:=rows||jsonb_build_array((base->'item'->n)||jsonb_build_object('mode_pajak',i->>'mode_pajak',
    'pajak_id',(i->>'pajak_id')::uuid,'kredit_ppn',i->>'kredit_ppn'));
  END IF;n:=n+1;
 END LOOP;
 RETURN base||jsonb_build_object('kontrak',59,'item',rows);
END $$;

CREATE FUNCTION lajur._cek_template_biaya_berulang59(t uuid,p_item jsonb)RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE root uuid;m lajur.pajak%ROWTYPE;BEGIN
 PERFORM lajur._cek_template_biaya58(t,lajur._item_dasar_biaya_berulang59(p_item));
 -- This template-only snapshot check does not pin a rate or today's version.
 -- The actual occurrence resolver takes ordered master SHARE locks later.
 FOR root IN SELECT DISTINCT(entry.value->>'pajak_id')::uuid FROM jsonb_array_elements(p_item) AS entry(value)
   WHERE entry.value->>'mode_pajak'<>'tanpa_pajak'LOOP
  SELECT * INTO m FROM lajur.pajak x WHERE(x.perusahaan_id,x.id)=(t,root);
  IF m.id IS NULL OR NOT m.aktif OR m.arah<>'beli'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN pembelian aktif milik perusahaan';END IF;
 END LOOP;
 -- First/next occurrence min-net/gross/MAX/50 validation remains the fresh HTTP
 -- canonical preview, and ALWAYS the canonical financial writer on execution.
 -- This SQL template API does not manufacture a draft/journal to validate it.
END $$;

CREATE FUNCTION lajur._isian_biaya_berulang59(t uuid,p_item jsonb,p_tanggal date)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE m lajur.pajak%ROWTYPE;v lajur.versi_pajak%ROWTYPE;i jsonb;rows jsonb;root uuid;akhir date;n integer:=0;BEGIN
 IF NOT EXISTS(SELECT FROM jsonb_array_elements(p_item) AS entry(value) WHERE entry.value->>'mode_pajak'<>'tanpa_pajak')THEN
  RETURN lajur._isian_biaya_berulang58(p_item,p_tanggal);
 END IF;
 FOR m IN SELECT x.* FROM lajur.pajak x WHERE x.perusahaan_id=t AND x.id IN(
   SELECT(entry.value->>'pajak_id')::uuid FROM jsonb_array_elements(p_item) AS entry(value) WHERE entry.value->>'mode_pajak'<>'tanpa_pajak')
   ORDER BY x.id FOR SHARE LOOP NULL;END LOOP;
 rows:=lajur._isian_biaya_berulang58(lajur._item_dasar_biaya_berulang59(p_item),p_tanggal);
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  IF i->>'mode_pajak'<>'tanpa_pajak'THEN
   root:=(i->>'pajak_id')::uuid;
   SELECT * INTO m FROM lajur.pajak x WHERE(x.perusahaan_id,x.id)=(t,root);
   IF m.id IS NULL OR NOT m.aktif OR m.arah<>'beli'THEN
    RAISE EXCEPTION USING ERRCODE='P0059',MESSAGE='Katalog PPN pembelian tidak aktif atau tidak tersedia';END IF;
   -- Select FIRST, validate AFTER. Never fall back to an older supported rate.
   SELECT * INTO v FROM lajur.versi_pajak x WHERE(x.perusahaan_id,x.pajak_id)=(t,root)
     AND x.mulai<=p_tanggal ORDER BY x.mulai DESC LIMIT 1;
   IF v.id IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='P0059',MESSAGE='Versi PPN belum tersedia pada tanggal Biaya';END IF;
   SELECT coalesce(v.sampai,min(x.mulai)-1)INTO akhir FROM lajur.versi_pajak x
     WHERE(x.perusahaan_id,x.pajak_id)=(t,root)AND x.mulai>v.mulai;
   IF akhir IS NOT NULL AND p_tanggal>akhir THEN
    RAISE EXCEPTION USING ERRCODE='P0059',MESSAGE='Tidak ada versi PPN efektif pada tanggal Biaya';END IF;
   IF v.perlakuan NOT IN('terutang','nol')OR v.metode<>'umum'OR v.tarif IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='P0059',MESSAGE='Versi PPN efektif belum didukung oleh mesin Biaya';END IF;
   IF i->>'kredit_ppn'='masukan'AND NOT lajur.akun_pajak_sesuai(t,'beli',v.akun)THEN
    RAISE EXCEPTION USING ERRCODE='P0059',MESSAGE='Akun PPN Masukan tidak tersedia';END IF;
   rows:=jsonb_set(rows,ARRAY[n::text],(rows->n)||jsonb_build_object(
     'mode_pajak',i->>'mode_pajak','versi_pajak',v.id,'kredit_ppn',i->>'kredit_ppn'));
  END IF;n:=n+1;
 END LOOP;
 RETURN rows;
END $$;

CREATE FUNCTION lajur._bukti_isian_biaya_berulang59(t uuid,p_item jsonb,p_tanggal date,p_isian jsonb,p_jenis text,p_alasan text)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE base jsonb;rows jsonb:='[]';i jsonb;r jsonb;v lajur.versi_pajak%ROWTYPE;n integer:=0;BEGIN
 IF p_jenis='gagal'AND p_alasan='pajak'AND(p_isian IS NULL OR p_isian='null'::jsonb)THEN RETURN NULL;END IF;
 base:=lajur._isian_biaya_berulang58(lajur._item_dasar_biaya_berulang59(p_item),p_tanggal);
 IF jsonb_typeof(p_isian)IS DISTINCT FROM'array'OR jsonb_array_length(p_isian)<>jsonb_array_length(base)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Isian PPN hasil jadwal tidak lengkap';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  r:=base->n;
  IF i->>'mode_pajak'<>'tanpa_pajak'THEN
   SELECT * INTO v FROM lajur.versi_pajak x WHERE(x.perusahaan_id,x.pajak_id,x.id)=
     (t,(i->>'pajak_id')::uuid,(p_isian->n->>'versi_pajak')::uuid);
   IF v.id IS NULL OR p_tanggal<v.mulai OR(v.sampai IS NOT NULL AND p_tanggal>v.sampai)
   OR v.perlakuan NOT IN('terutang','nol')OR v.metode<>'umum'OR v.tarif IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi PPN beku tidak sesuai akar atau tanggal jadwal';END IF;
   r:=r||jsonb_build_object('mode_pajak',i->>'mode_pajak','versi_pajak',v.id,'kredit_ppn',i->>'kredit_ppn');
  END IF;
  rows:=rows||jsonb_build_array(r);n:=n+1;
 END LOOP;
 IF rows IS DISTINCT FROM p_isian THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Isian PPN beku berbeda dari sumber jadwal';END IF;
 RETURN rows;
 -- No current master status/latest-version lookup: successful canonical items
 -- and their immutable version are the historical truth after the event.
END $$;

CREATE FUNCTION lajur._bukti_item_ppn_biaya_berulang59(t uuid,p_item jsonb,p_isian jsonb,p_actual jsonb,p_tanggal date,p_referensi text)RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE n integer;i jsonb;r jsonb;a jsonb;v lajur.versi_pajak%ROWTYPE;masuk numeric;dasar numeric;vat numeric;gross numeric;
 total numeric:=0;tax jsonb;account text;akhir date;BEGIN
 IF jsonb_typeof(p_actual)IS DISTINCT FROM'array'OR jsonb_array_length(p_actual)<>jsonb_array_length(p_item)
 OR jsonb_array_length(p_isian)<>jsonb_array_length(p_item)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian PPN canonical tidak lengkap';END IF;
 FOR n IN 0..jsonb_array_length(p_item)-1 LOOP
  i:=p_item->n;r:=p_isian->n;a:=p_actual->n;
  masuk:=(r->>'jumlah')::numeric*100;dasar:=masuk;vat:=0;tax:=NULL;account:=NULL;
  IF i->>'mode_pajak'<>'tanpa_pajak'THEN
   SELECT * INTO v FROM lajur.versi_pajak x WHERE(x.perusahaan_id,x.pajak_id,x.id)=
     (t,(i->>'pajak_id')::uuid,(r->>'versi_pajak')::uuid);
   IF v.id IS NULL OR p_tanggal<v.mulai OR(v.sampai IS NOT NULL AND p_tanggal>v.sampai)
   OR v.perlakuan NOT IN('terutang','nol')OR v.metode<>'umum'OR v.tarif IS NULL OR p_referensi=''THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber PPN canonical tidak sesuai jadwal';END IF;
   -- Bounds/arithmetic proof of the EXISTING09 writer, never a posting engine.
   IF i->>'mode_pajak'='termasuk'THEN vat:=round(masuk*v.tarif/(100+v.tarif));dasar:=masuk-vat;
   ELSE vat:=round(masuk*v.tarif/100);END IF;
   IF i->>'kredit_ppn'='masukan'THEN
    account:=v.akun;IF account IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun PPN Masukan beku tidak tersedia';END IF;
   END IF;
   -- The effective end is frozen by canonical09 while the root is locked. Do
   -- not consult later successors to reprice a previously recorded snapshot.
   IF a->'data_pajak'->>'sampai'IS NOT NULL THEN akhir:=(a->'data_pajak'->>'sampai')::date;ELSE akhir:=NULL;END IF;
   IF(v.sampai IS NOT NULL AND akhir IS DISTINCT FROM v.sampai)OR(akhir IS NOT NULL AND akhir<p_tanggal)THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas tanggal snapshot PPN canonical tidak sesuai';END IF;
   tax:=jsonb_build_object('id_versi',v.id,'mulai',v.mulai,'sampai',akhir,'tarif',v.tarif,
    'metode',v.metode,'perlakuan',v.perlakuan,'dasar_hukum',v.referensi,'pasal',v.pasal,
    'referensi_bukti',p_referensi,'mode',i->>'mode_pajak','pencatatan',i->>'kredit_ppn');
  END IF;
  gross:=dasar+vat;total:=total+gross;
  IF dasar<1 OR gross<1 OR total>100000000000000
  OR(a->>'urutan')::integer<>n+1
  OR(a->>'mode_bayar',a->>'penerima_id',a->>'uraian',a->>'akun_beban',(a->>'jumlah')::numeric,
     (a->>'dasar')::numeric,(a->>'ppn')::numeric,a->'data_pajak',a->>'akun_pajak',a->'tag',a->>'jatuh_tempo')
   IS DISTINCT FROM('terutang',r->>'penerima',r->>'uraian',r->>'akun_beban',gross,
     dasar,vat,coalesce(tax,'null'::jsonb),account,r->'tag',r->>'jatuh_tempo')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah, pajak atau snapshot item berbeda dari Biaya canonical';END IF;
 END LOOP;
END $$;

CREATE FUNCTION lajur._baris_ppn_biaya_berulang59(t uuid,p_doc uuid)RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH source AS(SELECT * FROM lajur.item_dokumen_biaya WHERE(perusahaan_id,dokumen_id)=(t,p_doc)),
 parts AS(
  SELECT akun_beban akun,CASE WHEN akun_pajak IS NOT NULL THEN dasar ELSE jumlah END::numeric debit,0::numeric kredit FROM source
  UNION ALL SELECT akun_pajak,ppn::numeric,0::numeric FROM source WHERE akun_pajak IS NOT NULL AND ppn>0
  UNION ALL SELECT akun_lawan,0::numeric,jumlah::numeric FROM source
 ),lines AS(SELECT akun,sum(debit)debit,sum(kredit)kredit FROM parts GROUP BY akun)
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit)ORDER BY(debit=0),akun)FROM lines
$$;

CREATE FUNCTION lajur.registri_biaya_berulang59()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0059_biaya_berulang_ppn'
$$;

REVOKE ALL ON FUNCTION lajur._item_dasar_biaya_berulang59(jsonb),lajur._normalisasi_biaya_berulang59(jsonb),
 lajur._cek_template_biaya_berulang59(uuid,jsonb),lajur._isian_biaya_berulang59(uuid,jsonb,date),
 lajur._bukti_isian_biaya_berulang59(uuid,jsonb,date,jsonb,text,text),
 lajur._bukti_item_ppn_biaya_berulang59(uuid,jsonb,jsonb,jsonb,date,text),
 lajur._baris_ppn_biaya_berulang59(uuid,uuid),lajur.registri_biaya_berulang59()
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_biaya_berulang59()
 TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- GENERATED PATCHES59: source58 SHA/anchor/OID/ACL preserving successors.
DO $reason59$
DECLARE actual text;BEGIN
 SELECT pg_get_constraintdef(c.oid,true)INTO STRICT actual FROM pg_constraint c
 JOIN pg_class r ON r.oid=c.conrelid WHERE c.conrelid='lajur.pelaksanaan_biaya_berulang58'::regclass
 AND c.conname='pelaksanaan_biaya_berulang58_alasan_check'AND c.contype='c'AND c.convalidated AND c.conenforced
 AND NOT c.condeferrable AND NOT c.condeferred AND r.relowner='lajur_pilot_owner'::regrole;
 IF actual IS DISTINCT FROM $oldreason59$CHECK (alasan = ANY (ARRAY[''::text, 'periode'::text, 'akun'::text, 'penerima'::text, 'data'::text, 'identitas'::text]))$oldreason59$THEN
 RAISE EXCEPTION 'Batas alasan pelaksanaan58 berbeda';END IF;
 ALTER TABLE lajur.pelaksanaan_biaya_berulang58 DROP CONSTRAINT pelaksanaan_biaya_berulang58_alasan_check;
 ALTER TABLE lajur.pelaksanaan_biaya_berulang58 ADD CONSTRAINT pelaksanaan_biaya_berulang58_alasan_check
 CHECK(alasan IN('','periode','akun','penerima','data','identitas','pajak'));
 SELECT pg_get_constraintdef(c.oid,true)INTO STRICT actual FROM pg_constraint c
 WHERE c.conrelid='lajur.pelaksanaan_biaya_berulang58'::regclass AND c.conname='pelaksanaan_biaya_berulang58_alasan_check';
 IF actual IS DISTINCT FROM $newreason59$CHECK (alasan = ANY (ARRAY[''::text, 'periode'::text, 'akun'::text, 'penerima'::text, 'data'::text, 'identitas'::text, 'pajak'::text]))$newreason59$THEN
 RAISE EXCEPTION 'Batas alasan pelaksanaan59 berbeda';END IF;
END $reason59$;

-- lajur.normalisasi_biaya_berulang58(jsonb): 71bf5f65de735ddb1797dbf2884caf133edf37965b8b3f9e523b782fd22050aa -> 57279dec45c3e3207b67e6b5d6606669179d950777fb07eec7e9379860af94e9
DO $patch59_normalizer$
DECLARE src text;definition text;before_attrs jsonb;after_src text;after_attrs jsonb;
 replacement text:=$body59_normalizer$
DECLARE mulai date;selesai date;bulan integer;rows jsonb:='[]';i jsonb;v text;jumlah numeric;total numeric:=0;pid uuid;tags jsonb;tempo integer;
BEGIN
 IF p?'kontrak'THEN RETURN lajur._normalisasi_biaya_berulang59(p);END IF;
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>131072
 OR NOT(p?&ARRAY['mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item'])
 OR p-ARRAY['mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item']::text[]<>'{}'
 OR jsonb_typeof(p->'mulai')IS DISTINCT FROM'string'OR(p->>'mulai')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR jsonb_typeof(p->'interval_bulan')IS DISTINCT FROM'number'OR(p->>'interval_bulan')!~'^[0-9]{1,3}$'
 OR jsonb_typeof(p->'tanpa_akhir')IS DISTINCT FROM'boolean'OR jsonb_typeof(p->'terapkan_tertunda')IS DISTINCT FROM'boolean'
 OR jsonb_typeof(p->'referensi')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'selesai')NOT IN('string','null')
 OR jsonb_typeof(p->'item')IS DISTINCT FROM'array' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian jadwal Biaya Berulang tidak lengkap';END IF;
 mulai:=(p->>'mulai')::date;bulan:=(p->>'interval_bulan')::integer;
 IF jsonb_typeof(p->'selesai')='string'THEN
  IF(p->>'selesai')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal selesai tidak valid';END IF;
  selesai:=(p->>'selesai')::date;
 END IF;
 IF(p->>'tanpa_akhir')::boolean IS DISTINCT FROM(selesai IS NULL)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih tanggal selesai atau tanpa akhir secara jelas';END IF;
 PERFORM lajur.tanggal_biaya_berulang58(mulai,bulan,selesai,1);
 IF length(btrim(p->>'referensi'))>160 OR(p->>'referensi')~'[[:cntrl:]]'OR jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi atau jumlah item Biaya Berulang tidak valid';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF jsonb_typeof(i)IS DISTINCT FROM'object'OR NOT(i?&ARRAY['penerima','uraian','akun_beban','jumlah','tag','tempo_hari','mode_bayar','mode_pajak'])
  OR i-ARRAY['penerima','uraian','akun_beban','jumlah','tag','tempo_hari','mode_bayar','mode_pajak']::text[]<>'{}'
  OR EXISTS(SELECT FROM jsonb_each(i)e WHERE e.key NOT IN('tag','tempo_hari')AND jsonb_typeof(e.value)<>'string')
  OR jsonb_typeof(i->'tag')IS DISTINCT FROM'array'OR jsonb_typeof(i->'tempo_hari')IS DISTINCT FROM'number'
  OR(i->>'tempo_hari')!~'^[0-9]{1,10}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item template Biaya Berulang tidak valid';END IF;
  IF i->>'mode_bayar'IS DISTINCT FROM'terutang'OR i->>'mode_pajak'IS DISTINCT FROM'tanpa_pajak'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya Berulang tahap ini hanya Bayar Nanti tanpa PPN';END IF;
  IF(i->>'tempo_hari')::numeric>2147483647 OR coalesce(i->>'jumlah','')!~'^[0-9]{1,13}([.][0-9]{1,2})?$'
  OR length(btrim(i->>'uraian'))NOT BETWEEN 1 AND 420 OR(i->>'uraian')~'[[:cntrl:]]'
  OR length(i->>'akun_beban')NOT BETWEEN 1 AND 200 OR(i->>'akun_beban')~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal, tempo, uraian atau akun template tidak valid';END IF;
  pid:=(i->>'penerima')::uuid;tempo:=(i->>'tempo_hari')::integer;jumlah:=(i->>'jumlah')::numeric;total:=total+jumlah*100;
  IF jumlah*100 NOT BETWEEN 1 AND 100000000000000 OR total>100000000000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal Biaya Berulang melampaui batas dokumen';END IF;
  tags:=i->'tag';
  IF jsonb_array_length(tags)>8 OR EXISTS(SELECT FROM jsonb_array_elements(tags)x WHERE jsonb_typeof(x)<>'string'OR length(x#>>'{}')NOT BETWEEN 1 AND 40 OR(x#>>'{}')~'[[:cntrl:]]')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tag item Biaya Berulang tidak valid';END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('penerima',pid,'uraian',btrim(i->>'uraian'),'akun_beban',i->>'akun_beban',
    'jumlah',trim_scale(jumlah)::text,'tag',tags,'tempo_hari',tempo,'mode_bayar','terutang','mode_pajak','tanpa_pajak'));
 END LOOP;
 RETURN jsonb_build_object('mulai',to_char(mulai,'YYYY-MM-DD'),'interval_bulan',bulan,'selesai',CASE WHEN selesai IS NULL THEN NULL ELSE to_char(selesai,'YYYY-MM-DD')END,
  'tanpa_akhir',selesai IS NULL,'referensi',btrim(p->>'referensi'),'terapkan_tertunda',(p->>'terapkan_tertunda')::boolean,'item',rows);
END $body59_normalizer$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.normalisasi_biaya_berulang58(jsonb)')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=false AND p.provolatile='i'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')AND p.prokind='f';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'71bf5f65de735ddb1797dbf2884caf133edf37965b8b3f9e523b782fd22050aa'
 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor Biaya Berulang59 normalizer berbeda';END IF;
 definition:=replace(definition,src,replacement);EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.normalisasi_biaya_berulang58(jsonb)');
 IF after_src IS DISTINCT FROM replacement OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'57279dec45c3e3207b67e6b5d6606669179d950777fb07eec7e9379860af94e9'THEN
 RAISE EXCEPTION 'Kontrak Biaya Berulang59 normalizer berubah di luar prosrc';END IF;
END $patch59_normalizer$;

-- lajur._cek_template_biaya58(uuid,jsonb): e990e63b28f3f636df53f2e362b7d0909acb20361442794274d70250b3e1855b -> 962bde1c19998b9410edb154e2fb06a42e158814a9191bac0b26e4f0b5f6fdf0
DO $patch59_template$
DECLARE src text;definition text;before_attrs jsonb;after_src text;after_attrs jsonb;
 replacement text:=$body59_template$
DECLARE i jsonb;c lajur.kontak%ROWTYPE;ap text;codes text[]:='{}';BEGIN
 IF EXISTS(SELECT FROM jsonb_array_elements(p_item) AS entry(value) WHERE entry.value->>'mode_pajak'<>'tanpa_pajak')THEN
  PERFORM lajur._cek_template_biaya_berulang59(t,p_item);RETURN;END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  SELECT * INTO c FROM lajur.kontak k WHERE(k.perusahaan_id,k.id)=(t,(i->>'penerima')::uuid)AND k.aktif;
  IF c.id IS NULL OR NOT'pemasok'=ANY(c.tipe)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih penerima pemasok aktif untuk Bayar Nanti';END IF;
  ap:=coalesce(nullif(c.detail->>'akun_utang',''),'2100');
  IF NOT lajur.akun_biaya_terutang_sesuai(t,i->>'akun_beban','beban')OR NOT lajur.akun_biaya_terutang_sesuai(t,ap,'utang')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun beban atau utang penerima tidak tersedia';END IF;
  codes:=codes||ARRAY[i->>'akun_beban',ap];
 END LOOP;
 IF(SELECT count(DISTINCT x)FROM unnest(codes)x)>50 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Template melebihi 50 baris jurnal';END IF;
END $body59_template$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._cek_template_biaya58(uuid,jsonb)')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=true AND p.provolatile='s'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')AND p.prokind='f';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'e990e63b28f3f636df53f2e362b7d0909acb20361442794274d70250b3e1855b'
 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor Biaya Berulang59 template berbeda';END IF;
 definition:=replace(definition,src,replacement);EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._cek_template_biaya58(uuid,jsonb)');
 IF after_src IS DISTINCT FROM replacement OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'962bde1c19998b9410edb154e2fb06a42e158814a9191bac0b26e4f0b5f6fdf0'THEN
 RAISE EXCEPTION 'Kontrak Biaya Berulang59 template berubah di luar prosrc';END IF;
END $patch59_template$;

-- lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid): b119adf2f3b540a966844bb8b1b2f1381cccf60f78bdeff7b499ee4868003631 -> bc20f3e083d0ec5760859e30a0ac23d4fbd8143180e3a0787bee166a307f2e42
DO $patch59_execution$
DECLARE src text;definition text;before_attrs jsonb;after_src text;after_attrs jsonb;
 replacement text:=$body59_execution$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;e lajur.pelaksanaan_biaya_berulang58%ROWTYPE;
 ke integer;hari date;doc uuid;save_key uuid;post_key uuid;journal uuid;event uuid:=gen_random_uuid();revision integer;
 rows jsonb;terposting jsonb:='[]';snap jsonb;state text:='berhasil';reason text:='';message text;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi<1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 100000 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan Biaya Berulang tidak valid';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('sistem')k;
 doc:=lajur.identitas_biaya_berulang58(t,p_akar,p_ordinal,'dokumen');
 save_key:=lajur.identitas_biaya_berulang58(t,p_akar,p_ordinal,'save');
 post_key:=lajur.identitas_biaya_berulang58(t,p_akar,p_ordinal,'post');
 IF cardinality(ARRAY(SELECT DISTINCT x FROM unnest(ARRAY[p_key,save_key,post_key])x))<>3 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci pelaksanaan dan kunci mesin harus berbeda';END IF;
 PERFORM lajur._kunci_nonce_biaya58(t,ARRAY[p_key,save_key,post_key]);
 SELECT * INTO e FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan untuk kejadian lain';END IF;
  RETURN lajur._hasil_biaya_berulang58(t,e.id);
 END IF;
 -- ALL canonical request keys precede any expense ROOT/DOC lock. Both nested
 -- ordinary writers may reacquire these same keys without introducing late locks.
 PERFORM lajur._awal_biaya_berulang58();
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key,save_key,post_key]);
 PERFORM pg_advisory_xact_lock(7146095,hashtext(t::text||'/'||p_akar::text));
 SELECT * INTO e FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan untuk kejadian lain';END IF;
  RETURN lajur._hasil_biaya_berulang58(t,e.id);
 END IF;
 IF EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.permintaan_id)=(t,p_key))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan untuk jadwal';END IF;
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 SELECT * INTO s FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.akar_id)=(t,p_akar)ORDER BY j.versi DESC LIMIT 1;
 IF s.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal Biaya Berulang tidak tersedia';END IF;
 IF s.aksi='hapus'OR NOT s.aktif THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'dokumen',NULL);END IF;
 SELECT coalesce(max(r.ordinal),0)+1 INTO ke FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.akar_id,r.jenis)=(t,p_akar,'berhasil');
 IF(s.versi,ke)IS DISTINCT FROM(p_versi,p_ordinal)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi atau urutan berubah; pilih ulang kejadian tertua';END IF;
 hari:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,ke);
 IF hari IS NULL THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL,'dokumen',NULL,'ordinal',ke);END IF;
 IF hari>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
 RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'dokumen',NULL,'tanggal',hari,'ordinal',ke);END IF;
 IF EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke,'gagal')
  AND r.waktu>clock_timestamp()-interval'5 minutes')THEN
 RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'dokumen',NULL,'tanggal',hari,'ordinal',ke);END IF;
 -- Never adopt an unrelated manually preempted deterministic document/key.
 IF EXISTS(SELECT FROM lajur.draf_dokumen_biaya d WHERE(d.perusahaan_id,d.id)=(t,doc))
 OR EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya d WHERE d.perusahaan_id=t AND d.permintaan_id IN(save_key,post_key))
 OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya d WHERE d.perusahaan_id=t AND d.permintaan_id IN(save_key,post_key))
 OR EXISTS(SELECT FROM lajur.jurnal j WHERE j.perusahaan_id=t AND j.permintaan_id IN(save_key,post_key))THEN
  state:='gagal';reason:='identitas';
 END IF;
 -- Known business failure rolls back BOTH writers, BY counter, draft, journal,
 -- anchors and audit together. Only the separate failed-attempt receipt survives.
 IF state='berhasil'THEN
  BEGIN
   rows:=lajur._isian_biaya_berulang59(t,s.item,hari);
   revision:=lajur.simpan_draf_dokumen_biaya(doc,0,save_key,'',hari,s.referensi,rows);
   journal:=lajur.posting_multibaris_biaya(doc,revision,post_key);
   terposting:=lajur._item_terposting_biaya58(t,doc);
  EXCEPTION
   WHEN SQLSTATE 'P0059' THEN state:='gagal';reason:='pajak';journal:=NULL;rows:=NULL;terposting:='[]';
   WHEN unique_violation THEN state:='gagal';reason:='identitas';journal:=NULL;terposting:='[]';
   WHEN datetime_field_overflow THEN state:='gagal';reason:='data';journal:=NULL;rows:=NULL;terposting:='[]';
   WHEN raise_exception OR invalid_parameter_value THEN
    GET STACKED DIAGNOSTICS message=MESSAGE_TEXT;
    IF message='Periode tidak tersedia'THEN reason:='periode';
    ELSIF s.payload->>'kontrak'='59'AND message IN(
     'Isi referensi bukti dan perlakuan PPN item','Versi PPN pembelian tidak tersedia atau ambigu',
     'Katalog PPN pembelian tidak aktif','Versi PPN umum tidak efektif atau tidak didukung pada tanggal ini',
     'Akun PPN Masukan tidak tersedia')THEN reason:='pajak';rows:=NULL;
    ELSIF message IN('Akun atau nilai jurnal tidak valid','Akun beban item tidak tersedia')THEN reason:='akun';
    ELSIF message='Penerima item tidak tersedia'THEN reason:='penerima';
    ELSIF message IN('Pemasok, utang atau jatuh tempo item tidak valid','Jatuh tempo item mendahului tanggal transaksi',
     'Nominal item atau jumlah dokumen tidak valid','Penerima, uraian, atau nominal item tidak valid','Baris jurnal tidak valid',
     'Jatuh tempo hasil jadwal di luar batas tanggal')THEN reason:='data';
    ELSE RAISE;END IF;
    state:='gagal';journal:=NULL;terposting:='[]';
  END;
 END IF;
 snap:=lajur._snapshot_biaya_berulang58(s,ke,hari,a,session_user::name,role_id,rows,terposting);
 INSERT INTO lajur.pelaksanaan_biaya_berulang58(perusahaan_id,id,akar_id,versi_id,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
  jenis,alasan,dokumen_id,jurnal_id,snapshot)
 VALUES(t,event,p_akar,s.id,ke,hari,p_key,a,session_user,role_id,state,reason,CASE WHEN state='berhasil'THEN doc ELSE NULL END,journal,snap);
 IF state='berhasil'THEN
  INSERT INTO lajur.asal_biaya_berulang58(perusahaan_id,dokumen_akar_id,pelaksanaan_id,jadwal_akar_id,versi_id,ordinal)
  VALUES(t,doc,event,p_akar,s.id,ke);
 END IF;
 RETURN lajur._hasil_biaya_berulang58(t,event);
END $body59_execution$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=true AND p.provolatile='v'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')AND p.prokind='f';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'b119adf2f3b540a966844bb8b1b2f1381cccf60f78bdeff7b499ee4868003631'
 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor Biaya Berulang59 execution berbeda';END IF;
 definition:=replace(definition,src,replacement);EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)');
 IF after_src IS DISTINCT FROM replacement OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'bc20f3e083d0ec5760859e30a0ac23d4fbd8143180e3a0787bee166a307f2e42'THEN
 RAISE EXCEPTION 'Kontrak Biaya Berulang59 execution berubah di luar prosrc';END IF;
END $patch59_execution$;

-- lajur.jaga_pelaksanaan_biaya_berulang58(): 146dd62960af32c2178713188aecb69cdd07bbb257a5c2fdf31cf822d581a1da -> 0921927a12d853b3e793683ba7243f1d9c9d18b73215e9ad07b541e5bbfdefc0
DO $patch59_proof$
DECLARE src text;definition text;before_attrs jsonb;after_src text;after_attrs jsonb;
 replacement text:=$body59_proof$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;d lajur.draf_dokumen_biaya%ROWTYPE;
 p lajur.posting_dokumen_biaya%ROWTYPE;j lajur.jurnal%ROWTYPE;origin lajur.asal_biaya_berulang58%ROWTYPE;
 hari date;doc uuid;sk uuid;pk uuid;rows jsonb;actual jsonb;expected jsonb;expected_lines jsonb;actual_lines jsonb;i jsonb;message text;count_items integer;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('sistem')k;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid)IS DISTINCT FROM(t,a,session_user::name,role_id)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pelaksanaan Biaya Berulang bukan Sistem perusahaan yang sah';END IF;
 SELECT * INTO STRICT s FROM lajur.jadwal_biaya_berulang58 v WHERE(v.perusahaan_id,v.id)=(t,NEW.versi_id);
 hari:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,NEW.ordinal);
 IF(s.akar_id,s.aktif,s.aksi='hapus',hari)IS DISTINCT FROM(NEW.akar_id,true,false,NEW.tanggal)OR hari IS NULL
 OR hari>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tanggal atau sumber pelaksanaan Biaya Berulang tidak sesuai';END IF;
 doc:=lajur.identitas_biaya_berulang58(t,NEW.akar_id,NEW.ordinal,'dokumen');
 sk:=lajur.identitas_biaya_berulang58(t,NEW.akar_id,NEW.ordinal,'save');
 pk:=lajur.identitas_biaya_berulang58(t,NEW.akar_id,NEW.ordinal,'post');
 IF NEW.alasan='identitas'AND NEW.snapshot->'isian'='null'::jsonb THEN rows:=NULL;
 ELSE
  BEGIN
   IF s.payload->>'kontrak'='59'THEN
    rows:=lajur._bukti_isian_biaya_berulang59(t,s.item,hari,NEW.snapshot->'isian',NEW.jenis,NEW.alasan);
   ELSE rows:=lajur._isian_biaya_berulang58(s.item,hari);END IF;
  EXCEPTION WHEN datetime_field_overflow THEN
   IF NEW.jenis<>'gagal'OR NEW.alasan<>'data'THEN RAISE;END IF;rows:=NULL;
  WHEN invalid_parameter_value THEN
   GET STACKED DIAGNOSTICS message=MESSAGE_TEXT;
   IF NEW.jenis<>'gagal'OR NEW.alasan<>'data'OR message<>'Jatuh tempo hasil jadwal di luar batas tanggal'THEN RAISE;END IF;rows:=NULL;
  END;
 END IF;
 actual:=CASE WHEN NEW.jenis='berhasil'THEN lajur._item_terposting_biaya58(t,doc)ELSE'[]'::jsonb END;
 expected:=lajur._snapshot_biaya_berulang58(s,NEW.ordinal,hari,a,session_user::name,role_id,rows,actual);
 IF NEW.snapshot IS DISTINCT FROM expected THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pelaksanaan Biaya Berulang tidak sesuai sumber';END IF;
 IF NEW.jenis='gagal'THEN
  IF EXISTS(SELECT FROM lajur.asal_biaya_berulang58 o WHERE(o.perusahaan_id,o.pelaksanaan_id)=(t,NEW.id))
  OR(NEW.alasan<>'identitas'AND(
   EXISTS(SELECT FROM lajur.draf_dokumen_biaya x WHERE(x.perusahaan_id,x.id)=(t,doc))
   OR EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya x WHERE(x.perusahaan_id,x.permintaan_id)=(t,sk))
   OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya x WHERE(x.perusahaan_id,x.permintaan_id)=(t,pk))
   OR EXISTS(SELECT FROM lajur.jurnal x WHERE(x.perusahaan_id,x.permintaan_id)=(t,pk))))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pelaksanaan gagal meninggalkan hasil Biaya sebagian';END IF;
  RETURN NULL;
 END IF;
 IF NEW.dokumen_id IS DISTINCT FROM doc OR rows IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas dokumen hasil Biaya Berulang tidak sesuai';END IF;
 SELECT * INTO STRICT d FROM lajur.draf_dokumen_biaya x WHERE(x.perusahaan_id,x.id)=(t,doc);
 SELECT * INTO STRICT p FROM lajur.posting_dokumen_biaya x WHERE(x.perusahaan_id,x.id)=(t,doc);
 SELECT * INTO STRICT j FROM lajur.jurnal x WHERE(x.perusahaan_id,x.id)=(t,NEW.jurnal_id);
 SELECT * INTO STRICT origin FROM lajur.asal_biaya_berulang58 o WHERE(o.perusahaan_id,o.dokumen_akar_id)=(t,doc);
 IF(d.tanggal,d.referensi,d.item,d.revisi,d.dibuat_oleh)IS DISTINCT FROM(hari,s.referensi,rows,1,a)
 OR(p.jurnal_id,p.pengguna_id,p.permintaan_id,p.revisi)IS DISTINCT FROM(NEW.jurnal_id,a,pk,1)
 OR(j.tanggal,j.permintaan_id,j.diposting_oleh,j.keterangan)IS DISTINCT FROM(hari,pk,a,'Biaya · '||d.nomor)
 OR(origin.pelaksanaan_id,origin.jadwal_akar_id,origin.versi_id,origin.ordinal)IS DISTINCT FROM(NEW.id,s.akar_id,s.id,NEW.ordinal)
 OR NOT EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya x
  WHERE(x.perusahaan_id,x.id,x.revisi,x.pengguna_id,x.permintaan_id)=(t,doc,1,a,sk)
  AND x.payload=jsonb_build_array(0,'',hari,s.referensi,rows))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Biaya canonical atau audit asal pengulangan tidak sesuai';END IF;
 IF NEW.ordinal>1 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 r
  WHERE(r.perusahaan_id,r.akar_id,r.ordinal,r.jenis)=(t,NEW.akar_id,NEW.ordinal-1,'berhasil'))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Biaya Berulang tidak boleh melompati ordinal';END IF;
 IF jsonb_array_length(actual)<>jsonb_array_length(rows)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian Biaya Berulang tidak lengkap';END IF;
 IF s.payload->>'kontrak'='59'THEN
  PERFORM lajur._bukti_item_ppn_biaya_berulang59(t,s.item,rows,actual,hari,s.referensi);
 ELSE
 FOR i IN SELECT value FROM jsonb_array_elements(actual)LOOP
  IF(i->>'mode_bayar',i->>'ppn',i->'data_pajak',i->'akun_pajak')
   IS DISTINCT FROM('terutang','0','null'::jsonb,'null'::jsonb)
  OR(i->>'penerima_id',i->>'uraian',i->>'akun_beban',(i->>'jumlah')::numeric,i->'tag',i->>'jatuh_tempo')
   IS DISTINCT FROM(rows->((i->>'urutan')::integer-1)->>'penerima',rows->((i->>'urutan')::integer-1)->>'uraian',
    rows->((i->>'urutan')::integer-1)->>'akun_beban',((rows->((i->>'urutan')::integer-1)->>'jumlah')::numeric*100),
    rows->((i->>'urutan')::integer-1)->'tag',rows->((i->>'urutan')::integer-1)->>'jatuh_tempo')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai atau perlakuan item Biaya Berulang berbeda dari template';END IF;
 END LOOP;
 END IF;
 IF EXISTS(SELECT FROM lajur.item_dokumen_biaya i LEFT JOIN lajur.jangkar_item_biaya m
  ON(m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
  WHERE(i.perusahaan_id,i.dokumen_id)=(t,doc)AND(m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan)
   IS DISTINCT FROM(doc,doc,i.urutan))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jangkar pembayaran hasil Biaya Berulang tidak sesuai';END IF;
 IF s.payload->>'kontrak'='59'THEN
  expected_lines:=lajur._baris_ppn_biaya_berulang59(t,doc);
 ELSE
 WITH lines AS(
  SELECT i.akun_beban akun,sum(i.jumlah) debit,0::numeric kredit FROM lajur.item_dokumen_biaya i WHERE(i.perusahaan_id,i.dokumen_id)=(t,doc)GROUP BY i.akun_beban
  UNION ALL SELECT i.akun_lawan,0::numeric,sum(i.jumlah)FROM lajur.item_dokumen_biaya i WHERE(i.perusahaan_id,i.dokumen_id)=(t,doc)GROUP BY i.akun_lawan
 )
 SELECT jsonb_agg(jsonb_build_object('akun',x.akun,'debit',x.debit,'kredit',x.kredit)ORDER BY(x.debit=0),x.akun)INTO expected_lines FROM lines x;
 END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.debit,'kredit',b.kredit)ORDER BY b.urutan)INTO actual_lines
 FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,NEW.jurnal_id);
 IF actual_lines IS DISTINCT FROM expected_lines THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal canonical tidak sesuai rincian Biaya Berulang';END IF;
 RETURN NULL;
END $body59_proof$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.jaga_pelaksanaan_biaya_berulang58()')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=true AND p.provolatile='v'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')AND p.prokind='f';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'146dd62960af32c2178713188aecb69cdd07bbb257a5c2fdf31cf822d581a1da'
 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor Biaya Berulang59 proof berbeda';END IF;
 definition:=replace(definition,src,replacement);EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.jaga_pelaksanaan_biaya_berulang58()');
 IF after_src IS DISTINCT FROM replacement OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'0921927a12d853b3e793683ba7243f1d9c9d18b73215e9ad07b541e5bbfdefc0'THEN
 RAISE EXCEPTION 'Kontrak Biaya Berulang59 proof berubah di luar prosrc';END IF;
END $patch59_proof$;

-- lajur.status_biaya_berulang58(uuid): 3db77e8892dff56dd72be53814eb8fd517f9002e3d0790d9c210de9a9e7691ba -> d11d867f6f839e120be6893535d44429d270604d78e74af126e9772d0b63b068
DO $patch59_status$
DECLARE src text;definition text;before_attrs jsonb;after_src text;after_attrs jsonb;
 replacement text:=$body59_status$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;n integer;hari date;last_attempt jsonb;BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('manusia')k;
 SELECT * INTO s FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.akar_id)=(t,p_akar)ORDER BY j.versi DESC LIMIT 1;
 IF s.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal Biaya Berulang tidak tersedia';END IF;
 SELECT coalesce(max(e.ordinal),0)INTO n FROM lajur.pelaksanaan_biaya_berulang58 e WHERE(e.perusahaan_id,e.akar_id,e.jenis)=(t,p_akar,'berhasil');
 hari:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,n+1);
 SELECT to_jsonb(e)INTO last_attempt FROM lajur.pelaksanaan_biaya_berulang58 e WHERE(e.perusahaan_id,e.akar_id)=(t,p_akar)ORDER BY e.waktu DESC,e.id DESC LIMIT 1;
 RETURN jsonb_build_object('jadwal',to_jsonb(s),'ordinal_berhasil',n,'ordinal_berikutnya',n+1,'tanggal_berikutnya',hari,
  'status',CASE WHEN s.aksi='hapus'THEN'dihentikan'WHEN NOT s.aktif THEN'dijeda'WHEN hari IS NULL THEN'selesai'
   WHEN last_attempt->>'jenis'='gagal'AND(last_attempt->>'ordinal')::integer=n+1 AND last_attempt->>'versi_id'=s.id::text THEN'tertahan'ELSE'aktif'END,
  'pelaksanaan_terakhir',last_attempt,'pelaksana','Sistem perusahaan','cakupan',CASE WHEN s.payload->>'kontrak'='59'THEN'Bayar Nanti dengan PPN per item'ELSE'Bayar Nanti tanpa PPN'END);
END $body59_status$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.status_biaya_berulang58(uuid)')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=true AND p.provolatile='s'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')AND p.prokind='f';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'3db77e8892dff56dd72be53814eb8fd517f9002e3d0790d9c210de9a9e7691ba'
 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor Biaya Berulang59 status berbeda';END IF;
 definition:=replace(definition,src,replacement);EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.status_biaya_berulang58(uuid)');
 IF after_src IS DISTINCT FROM replacement OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'d11d867f6f839e120be6893535d44429d270604d78e74af126e9772d0b63b068'THEN
 RAISE EXCEPTION 'Kontrak Biaya Berulang59 status berubah di luar prosrc';END IF;
END $patch59_status$;
