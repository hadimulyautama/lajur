-- PRIVATE integrator delta on pinned Tim Dua inputs. Retains input guards;
-- adds a real target discriminator, allocation-local budget and source chronology.
-- No source writer, grants, marker or exposure is introduced by this fragment.
CREATE OR REPLACE FUNCTION lajur._identitas_sumber_penyesuaian_valid(s jsonb,t uuid,p_parent uuid,p_journal uuid,p_line integer)RETURNS void
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE q jsonb;k text;u uuid;n integer;BEGIN
 q:=s->'source_identity';
 IF(s->>'kind'IN('kapitalisasi_sumber','reklas_dari_pengerjaan'))IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jenis sumber tidak sah';END IF;
 IF jsonb_typeof(q)IS DISTINCT FROM'object'OR pg_column_size(q)>8192
 OR(q->>'company_id',q->>'parent_id',q->>'journal_id',q->>'line')IS DISTINCT FROM(t::text,p_parent::text,p_journal::text,p_line::text)
 OR jsonb_typeof(q->'line')IS DISTINCT FROM'number'
 OR jsonb_typeof(q->'source_module')IS DISTINCT FROM'string'OR length(btrim(q->>'source_module'))NOT BETWEEN 1 AND 80
 OR q->>'scope'IS DISTINCT FROM(CASE s->>'kind'WHEN'kapitalisasi_sumber'THEN'asset_capitalization'WHEN'reklas_dari_pengerjaan'THEN'approved_capital_reclass'END)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi sumber ke aset induk belum bertipe atau belum sah';END IF;
 FOREACH k IN ARRAY ARRAY['document_id','version_id','event_id','owner_line_id','allocation_id']LOOP
  IF jsonb_typeof(q->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas dokumen/unit/alokasi sumber wajib';END IF;
  u:=lajur._uuid_penyesuaian_aset(q->>k);
 END LOOP;
 IF jsonb_typeof(q->'revision')IS DISTINCT FROM'number'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi sumber wajib';END IF;
 n:=lajur._angka_penyesuaian_aset(q->>'revision',1,999999999);
 IF q->>'target_kind'='existing_asset_improvement'THEN
  IF q->'unit_id'IS DISTINCT FROM'null'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perbaikan aset memakai identitas baris/alokasi sumber, bukan unit/register baru';END IF;
 ELSIF q->>'target_kind'='new_asset'THEN
  IF jsonb_typeof(q->'unit_id')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit perolehan baru wajib nyata';END IF;
  u:=lajur._uuid_penyesuaian_aset(q->>'unit_id');
 ELSE RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tipe target sumber wajib eksplisit';END IF;
 FOREACH k IN ARRAY ARRAY['source_fingerprint','tax_fingerprint']LOOP
  IF jsonb_typeof(q->k)IS DISTINCT FROM'string'OR(q->>k)!~'^[0-9a-f]{64}$'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti versi sumber/pajak belum terkunci';END IF;
 END LOOP;
END $$;

CREATE OR REPLACE FUNCTION lajur._sumber_tersedia_penyesuaian_aset(p_asset uuid,p_journal uuid,p_line integer)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s jsonb;used numeric;ceiling numeric;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 s:=lajur._sumber_buku_penyesuaian_aset(p_asset,p_journal,p_line);
 IF s IS NULL OR jsonb_typeof(s)IS DISTINCT FROM'object'OR pg_column_size(s)>16384
 OR(s->>'company',s->>'journal',s->>'line')IS DISTINCT FROM(t::text,p_journal::text,p_line::text)
 OR jsonb_typeof(s->'line')IS DISTINCT FROM'number'
 OR jsonb_typeof(s->'account')IS DISTINCT FROM'string'OR jsonb_typeof(s->'policy_reference')IS DISTINCT FROM'string'OR jsonb_typeof(s->'proof')IS DISTINCT FROM'string'
 OR s->'approved'IS DISTINCT FROM'true'::jsonb
 OR(s->>'kind'IN('kapitalisasi_sumber','reklas_dari_pengerjaan'))IS DISTINCT FROM true
 OR coalesce(length(btrim(s->>'policy_reference')),0)=0 OR coalesce(length(s->>'proof'),0)=0
 OR jsonb_typeof(s->'ceiling_minor')IS DISTINCT FROM'number'OR(s->>'ceiling_minor')!~'^[0-9]{1,15}$'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, biaya atau pajaknya belum terverifikasi';END IF;
 PERFORM lajur._identitas_sumber_penyesuaian_valid(s,t,p_asset,p_journal,p_line);
 ceiling:=(s->>'ceiling_minor')::numeric;
 SELECT coalesce(sum(c.jumlah),0)INTO used FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c
 WHERE(c.perusahaan_id,c.aset_id,c.jurnal_sumber,c.baris_sumber)=(t,p_asset,p_journal,p_line)
 AND c.bukti->'source_identity'->>'allocation_id'=s->'source_identity'->>'allocation_id';
 IF ceiling NOT BETWEEN 0 AND 100000000000000 OR used>ceiling THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Klaim sumber dan nilai kanonis tidak cocok';END IF;
 RETURN s||jsonb_build_object('available',ceiling-used);
END $$;

CREATE OR REPLACE FUNCTION lajur._hitung_penyesuaian_aset(p_asset uuid,p_data jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;s jsonb;parts jsonb:='[]'::jsonb;old jsonb;c jsonb;existing jsonb;period_binding jsonb;
 lines jsonb:='[]'::jsonb;kind text;pfx text;mode_value text;target uuid;source_id uuid;source_line integer;
 today_value date:=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date;ef date;start_day date;stop_day date;
 amount bigint:=0;residual bigint;months integer;n integer;i integer;v integer;new_id uuid;event_id uuid;plan_id uuid;
 total_cost numeric:=0;total_accum numeric:=0;fresh boolean;retired uuid;answer jsonb;
BEGIN
 PERFORM lajur._payload_penyesuaian_valid(p_data);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 b:=lajur._snapshot_penyesuaian_aset(p_asset);v:=lajur._angka_penyesuaian_aset(p_data->>'versi',0,999);
 IF v IS DISTINCT FROM(b->>'version')::integer THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi aset berubah; tinjau ulang';END IF;
 kind:=p_data->>'jenis';
 IF v=0 AND kind IN('mulai_komponen','hentikan_permanen')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan halaman Penyusutan Buku untuk jadwal asal; komponen revisi belum ada';END IF;
 mode_value:=b->>'mode';ef:=lajur._tanggal_penyesuaian_aset(p_data->>'efektif');
 IF(mode_value IN('dengan','tanpa'))IS DISTINCT FROM true OR b->'disposed'IS DISTINCT FROM'false'::jsonb
 OR ef<(b->>'effective')::date OR ef>today_value
 OR((b->>'last_posted')IS NOT NULL AND ef<=(b->>'last_posted')::date)
 OR((b->>'pending_old')IS NOT NULL AND(b->>'pending_old')::date<ef)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periksa status, jurnal aktual dan periode lama yang tertunda; tanggal tidak digeser';END IF;
 IF mode_value='dengan'AND(b->>'method',b->>'prorata')IS DISTINCT FROM('garis_lurus','bulan_penuh')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Metode atau prorata belum dipetakan';END IF;
 IF mode_value='tanpa'AND(b->'method'IS DISTINCT FROM'null'::jsonb OR b->'prorata'IS DISTINCT FROM'null'::jsonb)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanpa Penyusutan tidak menetapkan metode';END IF;
 SELECT to_jsonb(p)INTO period_binding FROM lajur.periode p WHERE p.perusahaan_id=t AND p.awal<=ef AND p.akhir>=ef;
 IF period_binding IS NULL OR period_binding->'terbuka'IS DISTINCT FROM'true'::jsonb
 OR(SELECT count(*)FROM lajur.periode p WHERE p.perusahaan_id=t AND p.awal<=ef AND p.akhir>=ef)<>1 THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode tanggal efektif tertutup atau tidak tersedia';END IF;
 FOR c IN SELECT x FROM jsonb_array_elements(b->'components')x LOOP
  PERFORM lajur._komponen_penyesuaian_valid(c,mode_value,(b->>'effective')::date,today_value,false);
 END LOOP;
 event_id:=md5('asset-adjustment/revision/'||t::text||'/'||p_asset::text||'/'||(v+1)::text)::uuid;
 IF kind<>'pisah_komponen'THEN
  IF kind='renovasi'AND p_data->>'komponen'=''AND jsonb_array_length(b->'components')=1 THEN
   old:=b->'components'->0;target:=(old->>'id')::uuid;
  ELSE
   target:=lajur._uuid_penyesuaian_aset(p_data->>'komponen');
   SELECT x INTO old FROM jsonb_array_elements(b->'components')x WHERE x->>'id'=target::text;
  END IF;
  IF old IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 END IF;
 IF kind IN('renovasi','ganti_komponen')THEN
  IF(p_data->>'sumber')!~'^[0-9a-f-]{36}:[1-9][0-9]{0,3}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih sumber biaya';END IF;
  source_id:=lajur._uuid_penyesuaian_aset(split_part(p_data->>'sumber',':',1));source_line:=lajur._angka_penyesuaian_aset(split_part(p_data->>'sumber',':',2),1,10000);
  s:=lajur._sumber_tersedia_penyesuaian_aset(p_asset,source_id,source_line);
  IF s->>'date'IS NULL OR s->>'ready'IS NULL OR ef<greatest((s->>'date')::date,(s->>'ready')::date)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal adopsi tidak boleh mendahului sumber dan kesiapan pekerjaan';END IF;
  amount:=lajur._uang_penyesuaian_aset(p_data->>'jumlah');
  IF amount<=0 OR amount>(s->>'available')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber sudah digunakan atau tidak mencukupi';END IF;
  IF mode_value='dengan'THEN residual:=lajur._uang_penyesuaian_aset(p_data->>'residu');months:=lajur._angka_penyesuaian_aset(p_data->>'umur',1,1200);start_day:=lajur._tanggal_penyesuaian_aset(p_data->>'mulai',true);
  ELSE
   IF(p_data->>'residu',p_data->>'umur',p_data->>'mulai')IS DISTINCT FROM('','','')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanpa Penyusutan tidak menerima umur, residu atau jadwal';END IF;
  END IF;
  IF start_day IS NOT NULL AND(s->>'ready'IS NULL OR start_day<(s->>'ready')::date)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kesiapan hasil pekerjaan belum mendukung mulai';END IF;
  IF s->>'kind'='kapitalisasi_sumber'THEN
   IF s->>'account'IS DISTINCT FROM b->>'asset_account'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal kapitalisasi sumber tidak cocok';END IF;
  ELSE
   IF NOT lajur._akun_aset_nonkas62(t,s->>'account')OR
    (s->>'account')=ANY(ARRAY[b->>'asset_account',b->>'accumulated_account',b->>'expense_account',b->>'advance_account',b->>'payable_account'])
    OR s->>'scope'IS DISTINCT FROM'pengerjaan_disetujui'THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber pengerjaan bukan kas, utang, pajak, DP, stok atau aset yang sudah diakui';END IF;
   lines:=jsonb_build_array(jsonb_build_object('akun',b->>'asset_account','debit',amount,'kredit',0),
    jsonb_build_object('akun',s->>'account','debit',0,'kredit',amount));
  END IF;
 END IF;
 IF kind='renovasi'THEN
  IF old->'start'<>'null'::jsonb AND(old->>'posted_months')::integer<(old->>'months')::integer THEN
   IF start_day IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jadwal lama aktif; isi tanggal penerus eksplisit';END IF;
   IF lajur.tanggal_susut63(start_day,1)<>lajur.tanggal_susut63((old->>'start')::date,(old->>'posted_months')::integer+1)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi tidak boleh melewati periode jadwal aktif';END IF;
  END IF;
  IF old->'stop'IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen tidak diaktifkan ulang melalui renovasi';END IF;
  c:=old||jsonb_build_object('cost',(old->>'cost')::bigint+amount,'residual',residual,'months',months,'start',start_day,
   'opening_accumulated',(old->>'accumulated')::bigint,'posted_months',0,'plan_id',NULL);
 ELSIF kind='ganti_komponen'THEN
  IF jsonb_array_length(b->'components')<2 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pisahkan alokasi komponen dahulu';END IF;
  IF lajur._uang_penyesuaian_aset(p_data->>'hasil_pelepasan')<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Hasil pelepasan tidak nihil; kontrak penerimaan dan laba/rugi belum dipetakan';END IF;
  new_id:=lajur._uuid_penyesuaian_aset(p_data->>'baru_id');
  IF length(btrim(p_data->>'nama'))NOT BETWEEN 1 AND 160 OR EXISTS(SELECT FROM lajur.komponen_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.id)=(t,new_id))
  OR EXISTS(SELECT FROM jsonb_array_elements(b->'components')x WHERE x->>'id'=new_id::text)
  OR EXISTS(SELECT FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,new_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas atau nama komponen baru tidak sah';END IF;
  IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,p_data->>'akun_rugi','beban','debit',true)
   AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))
  OR(p_data->>'akun_rugi')=ANY(ARRAY[b->>'asset_account',b->>'accumulated_account',b->>'expense_account',s->>'account'])THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun rugi pelepasan tidak sah';END IF;
  retired:=target;
  IF(old->>'accumulated')::bigint>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('akun',b->>'accumulated_account','debit',(old->>'accumulated')::bigint,'kredit',0));END IF;
  IF(old->>'cost')::bigint>(old->>'accumulated')::bigint THEN lines:=lines||jsonb_build_array(jsonb_build_object('akun',p_data->>'akun_rugi','debit',(old->>'cost')::bigint-(old->>'accumulated')::bigint,'kredit',0));END IF;
  IF(old->>'cost')::bigint>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('akun',b->>'asset_account','debit',0,'kredit',(old->>'cost')::bigint));END IF;
  c:=jsonb_build_object('id',new_id,'name',btrim(p_data->>'nama'),'cost',amount,'accumulated',0,'residual',residual,'months',months,
   'start',start_day,'stop',NULL,'predecessor',target,'opening_accumulated',0,'posted_months',0,'plan_id',NULL);
 ELSIF kind='mulai_komponen'THEN
  IF mode_value<>'dengan'OR old->'start'IS DISTINCT FROM'null'::jsonb OR old->'stop'IS DISTINCT FROM'null'::jsonb OR(old->>'posted_months')::integer<>0 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Komponen sudah mulai, dihentikan, atau tidak dapat diaktifkan';END IF;
  start_day:=lajur._tanggal_penyesuaian_aset(p_data->>'mulai');
  c:=old||jsonb_build_object('start',start_day,'opening_accumulated',(old->>'accumulated')::bigint,'plan_id',NULL);
 ELSIF kind='hentikan_permanen'THEN
  IF mode_value<>'dengan'OR old->'start'='null'::jsonb OR old->'stop'IS DISTINCT FROM'null'::jsonb OR ef<=(old->>'start')::date THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Komponen belum mulai atau sudah dihentikan permanen';END IF;
  -- Authority/legal reason must be validated by the shared Finance hook.
  IF lajur._otorisasi_henti_penyesuaian_aset(p_asset,target,ef,p_data->>'alasan',p_data->>'referensi')IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Dasar penghentian permanen belum berwenang';END IF;
  c:=old||jsonb_build_object('stop',ef);
 ELSIF kind='pisah_komponen'THEN
  IF jsonb_array_length(b->'components')<>1 OR b->'components'->0->'stop'IS DISTINCT FROM'null'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Komponen sudah dipisah atau dihentikan';END IF;
  n:=lajur._angka_penyesuaian_aset(p_data->>'jumlah_komponen',2,50);
  FOR i IN 0..n-1 LOOP
   pfx:='c'||i::text||'_';new_id:=lajur._uuid_penyesuaian_aset(p_data->>(pfx||'id'));
   IF new_id=(b->'components'->0->>'id')::uuid OR EXISTS(SELECT FROM lajur.komponen_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.id)=(t,new_id))OR EXISTS(SELECT FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,new_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas komponen pernah digunakan';END IF;
   IF mode_value='dengan'THEN residual:=lajur._uang_penyesuaian_aset(p_data->>(pfx||'residu'));months:=lajur._angka_penyesuaian_aset(p_data->>(pfx||'umur'),1,1200);start_day:=lajur._tanggal_penyesuaian_aset(p_data->>(pfx||'mulai'),true);
   ELSE
    IF(p_data->>(pfx||'residu'),p_data->>(pfx||'umur'),p_data->>(pfx||'mulai'))IS DISTINCT FROM('','','')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanpa Penyusutan tidak menerima jadwal komponen';END IF;
    residual:=NULL;months:=NULL;start_day:=NULL;
   END IF;
   IF b->'components'->0->'start'<>'null'::jsonb AND(b->'components'->0->>'posted_months')::integer<(b->'components'->0->>'months')::integer THEN
    IF start_day IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih tanggal penerus eksplisit untuk setiap komponen';END IF;
    IF lajur.tanggal_susut63(start_day,1)<>lajur.tanggal_susut63((b->'components'->0->>'start')::date,(b->'components'->0->>'posted_months')::integer+1)THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemisahan tidak boleh melewati periode jadwal aktif';END IF;
   END IF;
   c:=jsonb_build_object('id',new_id,'name',btrim(p_data->>(pfx||'nama')),'cost',lajur._uang_penyesuaian_aset(p_data->>(pfx||'biaya')),
    'accumulated',lajur._uang_penyesuaian_aset(p_data->>(pfx||'akumulasi')),'residual',residual,'months',months,'start',start_day,'stop',NULL,
    'predecessor',NULL,'opening_accumulated',lajur._uang_penyesuaian_aset(p_data->>(pfx||'akumulasi')),'posted_months',0,'plan_id',NULL);
   parts:=parts||jsonb_build_array(c);
  END LOOP;
 END IF;
 IF kind<>'pisah_komponen'THEN
  FOR existing IN SELECT x FROM jsonb_array_elements(b->'components')x LOOP
   parts:=parts||jsonb_build_array(CASE WHEN existing->>'id'=target::text THEN c ELSE existing END);
  END LOOP;
 END IF;
 IF jsonb_array_length(parts)NOT BETWEEN 1 AND 50 OR(SELECT count(DISTINCT x->>'id')FROM jsonb_array_elements(parts)x)<>jsonb_array_length(parts)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas komponen berulang';END IF;
 answer:='[]'::jsonb;
 FOR c IN SELECT x FROM jsonb_array_elements(parts)x LOOP
  fresh:=c->'plan_id'='null'::jsonb;
  PERFORM lajur._komponen_penyesuaian_valid(c,mode_value,ef,today_value,fresh);
  IF fresh THEN
   IF c->'start'<>'null'::jsonb THEN
    IF b->>'ready'IS NULL OR(c->>'start')::date<(b->>'ready')::date THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kesiapan jadwal baru belum terverifikasi';END IF;
    IF lajur._otorisasi_rencana_penyesuaian_aset(p_asset,jsonb_build_object('component',c,'source',s,'before',b,'period',period_binding),kind,p_data->>'referensi')IS DISTINCT FROM true THEN
     RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Tindakan aktivasi dan tanggal efektif belum ditinjau sesuai kebijakan';END IF;
   END IF;
   plan_id:=md5('asset-adjustment/plan/'||t::text||'/'||p_asset::text||'/'||(v+1)::text||'/'||(c->>'id'))::uuid;
   c:=c||jsonb_build_object('plan_id',plan_id);
  END IF;
  total_cost:=total_cost+(c->>'cost')::bigint;total_accum:=total_accum+(c->>'accumulated')::bigint;
  answer:=answer||jsonb_build_array(c);
 END LOOP;
 parts:=answer;
 IF total_cost NOT BETWEEN 0 AND 100000000000000 OR total_accum NOT BETWEEN 0 AND total_cost
 OR(kind='pisah_komponen'AND(total_cost,total_accum)IS DISTINCT FROM((b->>'cost')::numeric,(b->>'accumulated')::numeric))THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total alokasi dan buku induk tidak cocok';END IF;
 IF(SELECT coalesce(sum((x->>'debit')::numeric-(x->>'kredit')::numeric),0)FROM jsonb_array_elements(lines)x)<>0 THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal penyesuaian tidak seimbang';END IF;
 answer:=jsonb_build_object('actor',a,'principal',session_user,'principal_oid',lajur.oid_aktor41(),'event',event_id,'kind',kind,'effective',ef,'version',v+1,'before_state',b,
 'after_state',b||jsonb_build_object('version',v+1,'effective',ef,'components',parts,'cost',total_cost,'accumulated',total_accum),
 'components',parts,'lines',lines,'source',s,'amount',amount,'retired',retired,'period',period_binding);
 IF pg_column_size(answer)>196608 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pratinjau melebihi batas';END IF;
 RETURN answer;
END $$;
