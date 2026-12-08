"""Deterministic formal62 adoption of the reviewed private asset implementation.

This renders source only. It never connects to a database, installs a grant,
opens an environment gate, or claims Finance approval. Candidate bytes stay
unchanged so their existing evidence remains attributable to the original pin.
"""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
FORMAL=ROOT/'qa/aset_tetap/formal62'
ORDER=('aset_request.sql','aset_register.sql','aset_nonstok.sql','aset_penerimaan.sql','aset_penawaran.sql','aset_susut.sql','aset_susut_posting.sql','aset_susut_koreksi.sql')
TOKENS={'fixture_pokok_terpisah':'tanpa_ppn_biaya_bunga','fixture_buku_eksplisit':'buku_eksplisit','fixture_garis_lurus_bulan_penuh':'garis_lurus_bulan_penuh','terverifikasi_skenario':'terverifikasi','ditinjau_fixture':'ditinjau','pelepasan_terverifikasi_fixture':'penghentian_permanen','balik_penuh_fixture':'balik_penuh'}
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Private source anchor changed: '+a[:100])
 return s.replace(a,b)
def function(s,name,edit):
 pattern=r'CREATE FUNCTION lajur\.'+re.escape(name)+r'\(.*?\$\$;'
 m=re.search(pattern,s,re.S)
 if not m:raise ValueError('Private function missing: '+name)
 return s[:m.start()]+edit(m[0])+s[m.end():]
def financial(s,name,route):
 def edit(src):
  src=once(src,"PERFORM lajur.klaim_request_aset_kandidat(p_key,'"+route+"',payload,p_event);","PERFORM lajur._mulai_request_keuangan_aset62(p_key,'"+route+"',payload,p_event);")
  src=once(src,' RETURN p_event;',' PERFORM lajur._selesai_request_keuangan_aset62(p_key,\''+route+"',payload,p_event);\n RETURN p_event;")
  return src
 return function(s,name,edit)
def private_sources():
 pins=json.loads((FORMAL/'PRIVATE-SOURCE-PINS.json').read_text())
 if pins['source']!='fc9a03d4c5bf88d4c5a2211cee56ecd397e88ca1':raise ValueError('Final private handoff differs')
 chunks=[]
 for name in ORDER:
  raw=(ROOT/'qa/aset_tetap/candidate'/name).read_bytes()
  if hashlib.sha256(raw).hexdigest()!=pins['files'][name]:raise ValueError('Unreviewed private source: '+name)
  text=raw.decode()
  for old,new in TOKENS.items():text=text.replace(old,new)
  if name=='aset_request.sql':
   text=text.replace("'koreksi_susut'","'koreksi_susut','profil_akun'")
  # A marker accompanies each private document/acquisition lock. New request
  # locks are rejected before waiting once a document lock has been acquired.
  text=re.sub(r"(?m)^( +)PERFORM pg_advisory_xact_lock\(hashtextextended\('((?:nonstok/(?:acquisition|quote)|aset-register/asset)/)'",r"\1PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n\1PERFORM pg_advisory_xact_lock(hashtextextended('\2'",text)
  if name=='aset_penawaran.sql':
   text=once(text,"  FOR lock_key IN SELECT x FROM unnest(ARRAY[p_key,order_key])x ORDER BY x LOOP\n   PERFORM pg_advisory_xact_lock(hashtextextended('aset/request/'||t::text||'/'||lock_key::text,0));\n  END LOOP;","  PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key,order_key]);")
  if name=='aset_nonstok.sql':
   text=financial(text,'simpan_nonstok_kandidat','nonstok')
   text=once(text," IF to_regclass('lajur.antrean_nomor_jurnal37')IS NOT NULL THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter sumber/penomoran aset ke ledger lengkap belum disahkan; posting ditahan';\n END IF;"," PERFORM lajur._kontrak_aset62();")
   text=once(text,' SELECT * INTO profile FROM lajur.profil_nonstok_kandidat WHERE perusahaan_id=t;'," SELECT perusahaan_id,akun_aset,akun_dp,akun_utang,'tanpa_ppn_biaya_bunga',referensi INTO profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1;")
   text=once(text,' PERFORM 1 FROM lajur.profil_nonstok_kandidat WHERE perusahaan_id=t FOR SHARE;'," PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))ORDER BY revisi FOR SHARE;")
   a="  IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,k)AND r.aktif AND r.kategori='aset'AND r.saldo_normal='debit'\n   AND NOT lajur.akun_biaya_terutang_sesuai(t,k,'kas')AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,k)AND z.aktif))THEN"
   text=once(text,a,"  IF NOT lajur._akun_aset_nonkas62(t,k)THEN")
   text=once(text,"'profil',to_jsonb(profile),","'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)),")
   text=once(text," IF p_event IS NULL OR p_event=p_id"," IF asset.mode='dengan'AND coalesce((SELECT akun_beban IS NOT NULL AND akun_akumulasi IS NOT NULL FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1),false)IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun penyusutan untuk aset Dengan Penyusutan sebelum transaksi';END IF;\n IF p_event IS NULL OR p_event=p_id")
  if name=='aset_susut_posting.sql':
   text=financial(text,'posting_susut_fixture','posting_susut')
   text=once(text," IF current_setting('transaction_isolation')<>'read committed'OR to_regclass('lajur.antrean_nomor_jurnal37')IS NOT NULL THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter sumber/penomoran ledger lengkap belum disahkan; posting ditahan';END IF;"," PERFORM lajur._kontrak_aset62();")
   text=once(text,' SELECT * INTO profile FROM lajur.profil_susut_posting_kandidat WHERE perusahaan_id=t;'," SELECT perusahaan_id,akun_beban,akun_akumulasi,'garis_lurus_bulan_penuh',referensi INTO profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;")
   text=once(text,"'profil',to_jsonb(profile),","'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)),")
  if name=='aset_susut_koreksi.sql':
   text=financial(text,'balik_susut_fixture','koreksi_susut')
   text=once(text," IF current_setting('transaction_isolation')<>'read committed'OR to_regclass('lajur.antrean_nomor_jurnal37')IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter pembalik/penomoran lengkap belum disahkan; koreksi ditahan';END IF;"," PERFORM lajur._kontrak_aset62();")
  chunks.append('-- Audited private source '+name+' SHA256 '+pins['files'][name]+'\n'+text)
 return '\n\n'.join(chunks)

RPCS=(
 ('simpan_aset_register','simpan_aset_register62','uuid,integer,uuid,text,jsonb','uuid',False),
 ('buat_perolehan_nonstok_kandidat','buat_perolehan_aset62','uuid,uuid,uuid,uuid,text,date,text,text','uuid',False),
 ('saldo_nonstok_kandidat','saldo_perolehan_aset62','uuid','jsonb',True),
 ('snapshot_nonstok_kandidat','snapshot_perolehan_aset62','uuid,uuid,text,jsonb,uuid','jsonb',True),
 ('simpan_nonstok_kandidat','simpan_perolehan_aset62','uuid,uuid,uuid,text,jsonb,uuid,text','uuid',False),
 ('simpan_penawaran_aset_kandidat','simpan_penawaran_aset62','uuid,uuid,uuid,integer,text,jsonb','uuid',False),
 ('bukti_aktif_aset_kandidat','bukti_aktif_aset62','uuid,uuid','jsonb',True),
 ('simpan_penerimaan_aset_kandidat','simpan_penerimaan_aset62','uuid,uuid,uuid,uuid,integer,text,jsonb','uuid',False),
 ('simpan_rencana_susut_kandidat','simpan_rencana_susut62','uuid,uuid,uuid,text,jsonb','uuid',False),
 ('snapshot_review_susut_kandidat','snapshot_review_susut62','uuid','jsonb',True),
 ('review_susut_fixture','review_susut62','uuid,uuid,uuid,jsonb','uuid',False),
 ('snapshot_susut_posting_kandidat','snapshot_posting_susut62','uuid,date','jsonb',True),
 ('posting_susut_fixture','posting_susut62','uuid,date,uuid,uuid,text','uuid',False),
 ('snapshot_koreksi_susut_kandidat','snapshot_koreksi_susut62','uuid,uuid,jsonb','jsonb',True),
 ('balik_susut_fixture','balik_susut62','uuid,uuid,uuid,uuid,jsonb,text','uuid',False),
)

def registry():
 rows=[]
 for n in range(4,62):
  paths=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'))
  if len(paths)!=1:raise ValueError('Exact predecessor source required')
  p=paths[0];rows.append((p.stem,hashlib.sha256(p.read_bytes()).hexdigest()))
 values=','.join("('"+n+"','"+sha+"')"for n,sha in rows)
 return f"""CREATE FUNCTION lajur.registri_aset_tetap62()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0062_aset_tetap'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=59
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES {values}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0062_aset_tetap')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_aset_tetap62()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_aset_tetap62()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur._kontrak_aset62()RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF lajur.registri_aset_tetap62()IS NULL OR to_regclass('lajur.antrean_nomor_jurnal37')IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kontrak Aset Tetap dan penomoran kanonis belum siap';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kontrak_aset62()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
"""

def wrappers():
 result=[]
 for old,new,args,ret,readonly in RPCS:
  argslist=args.split(',');call=','.join('$'+str(i)for i in range(1,len(argslist)+1))
  if old=='simpan_aset_register':
   body="""DECLARE t uuid;a uuid;data jsonb:=$5;number text;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 PERFORM lajur._kunci_request_aset62(t,ARRAY[$3]);
 IF $4 IN('tambah','ubah_info')THEN
  SELECT nomor INTO number FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,$1);
  IF $4='tambah'THEN
   IF data->>'nomor'IS DISTINCT FROM''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor aset diberikan otomatis saat Simpan';END IF;
   IF number IS NULL THEN number:=lajur._nomor_aset62(t);END IF;
   data:=jsonb_set(data,'{nomor}',to_jsonb(number));
  ELSIF number IS NULL OR data->>'nomor'IS DISTINCT FROM number THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor aset historis tetap; ubah informasi melalui referensi aset yang sama';
  END IF;
 END IF;
 IF $4='ubah_info'AND data->>'mode'='dengan'
 AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)
 WHERE(h.perusahaan_id,h.aset_id)=(t,$1)AND e.jenis<>'buat')
 AND coalesce((SELECT akun_beban IS NOT NULL AND akun_akumulasi IS NOT NULL FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,$1)ORDER BY revisi DESC LIMIT 1),false)IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun penyusutan yang kosong pada pengaturan aset sebelum memilih Dengan Penyusutan';END IF;
 RETURN lajur.simpan_aset_register($1,$2,$3,$4,data);
END"""
  else:body='BEGIN\n PERFORM lajur._kontrak_aset62();\n RETURN lajur.'+old+'('+call+');\nEND'
  result.append('CREATE FUNCTION lajur.'+new+'('+args+')RETURNS '+ret+' LANGUAGE plpgsql '+('STABLE 'if readonly else'VOLATILE ')+'SECURITY DEFINER SET search_path=pg_catalog AS $$\n'+body+' $$;\nREVOKE ALL ON FUNCTION lajur.'+new+'('+args+')FROM PUBLIC,lajur_pilot_identity;\nGRANT EXECUTE ON FUNCTION lajur.'+new+'('+args+')TO lajur_pilot_a,lajur_pilot_b;')
 return '\n'.join(result)

SHARED_PINS={
 'lajur.kunci_request_biaya(uuid,uuid[])':'e5bb9af7454fc11570bec3f0c1f2495c1dc66d3fdf0779865f34a9547e51b261',
 'lajur._sumber_nomor_jurnal37(uuid,uuid)':'34bd40df6f0910b6232c42730622b29da8e475d1e3136831a70983f1be60f57b',
 'lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)':'aeab2ce310bd142cc82b4da89747c7df22d56ecfddfb863ca83fab0be6a99150',
}

def surgical_body(signature,before_sha,body):
 if '$newbody62$'in body or not re.fullmatch('[0-9a-f]{64}',before_sha):raise ValueError('Unsafe source pin')
 after_sha=hashlib.sha256(body.encode()).hexdigest()
 return f"""DO $surgical62$
DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;after_src text;
 expected text:=$newbody62${body}$newbody62$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('{signature}')AND p.proowner='lajur_pilot_owner'::regrole
 AND p.proconfig=ARRAY['search_path=pg_catalog']AND p.provolatile='v';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'{before_sha}'OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline shared62 differs: {signature}';END IF;
 EXECUTE replace(definition,src,expected);
 SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('{signature}');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM attrs OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'{after_sha}'THEN
 RAISE EXCEPTION 'Shared62 changed unrelated function attributes: {signature}';END IF;
END $surgical62$;
"""

def shared_bridge(rows):
 bodies={r['signature']:r['body']for r in rows}
 for signature,sha in SHARED_PINS.items():
  if signature not in bodies or hashlib.sha256(bodies[signature].encode()).hexdigest()!=sha:raise ValueError('Exact source61 function required: '+signature)
 common=bodies['lajur.kunci_request_biaya(uuid,uuid[])']
 common=once(common,'classid IN(7146072,7146081,7146095)','classid IN(7146072,7146081,7146095,7146097)')
 suffix=""" IF EXISTS(SELECT FROM lajur.request_aset_kandidat WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Aset Tetap';END IF;
 IF EXISTS(SELECT FROM lajur.kas_bank_permintaan WHERE perusahaan_id=p_tenant AND kunci=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Rekonsiliasi Bank';END IF;
"""
 i=common.rfind('END ')
 if i<0:raise ValueError('Shared source ending differs')
 common=common[:i]+suffix+common[i:]
 bank=bodies['lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)']
 a=" PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/request/'||t::text||'/'||p_key::text,0));"
 bank=once(bank,a,' PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);\n'+a)
 a=" PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/account/'||t::text||'/'||p_akun,0));"
 bank=once(bank,a," PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);\n PERFORM lajur.cek_request_baru_biaya(t,p_key);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text||'/'||p_akun));\n"+a)
 return surgical_body('lajur.kunci_request_biaya(uuid,uuid[])',SHARED_PINS['lajur.kunci_request_biaya(uuid,uuid[])'],common)+surgical_body('lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)',SHARED_PINS['lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer)'],bank)


def classifier():
 return """DO $clone_source62$
DECLARE src text;definition text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,definition FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_nomor_jurnal37(uuid,uuid)')AND proowner='lajur_pilot_owner'::regrole;
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'34bd40df6f0910b6232c42730622b29da8e475d1e3136831a70983f1be60f57b'
 OR strpos(definition,'CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(')<>1 THEN RAISE EXCEPTION 'Prior source37 differs';END IF;
 EXECUTE replace(definition,'CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(','CREATE FUNCTION lajur._sumber_jurnal61_aset62(');
END $clone_source62$;
REVOKE ALL ON FUNCTION lajur._sumber_jurnal61_aset62(uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old_source record;new_count integer;
BEGIN
 SELECT * INTO STRICT old_source FROM lajur._sumber_jurnal61_aset62(p_perusahaan,p_jurnal);
 SELECT count(*)INTO new_count FROM(
  SELECT id FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)AND jenis<>'buat'
  UNION ALL SELECT id FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)
  UNION ALL SELECT id FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)
 )s;
 IF new_count>1 OR(new_count>0 AND old_source.mesin<>'LAMA')THEN RAISE EXCEPTION 'Satu jurnal memiliki beberapa sumber aset/kanonis';END IF;
 IF new_count=0 THEN RETURN QUERY SELECT old_source.mesin,old_source.peristiwa_id,old_source.kaki,old_source.asal_jurnal;RETURN;END IF;
 RETURN QUERY
 SELECT CASE coalesce(b.jenis,e.jenis)WHEN'dp'THEN'DPA'WHEN'akui'THEN'AT'WHEN'alokasi'THEN'AAP'WHEN'bayar'THEN'BAT'END,
 e.id,CASE WHEN e.jenis='balik'THEN'balik'ELSE'catat'END,b.jurnal_id
 FROM lajur.event_nonstok_kandidat e LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,e.asal_id)
 WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal)AND e.jenis<>'buat'
 UNION ALL SELECT 'SUSUT',e.id,'catat',NULL::uuid FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal)
 UNION ALL SELECT 'SUSUT',e.id,'balik',s.jurnal_id FROM lajur.koreksi_susut_kandidat e JOIN lajur.entry_susut_kandidat s ON(s.perusahaan_id,s.id)=(e.perusahaan_id,e.asal_id)
 WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal);
END $$;
"""

# No table is populated by this migration. Every setup is explicit through a
# tenant-scoped public writer after rollout; the full install remains atomic.
def install_sql(shared_rows):
 private=private_sources()
 tables=re.findall(r'CREATE TABLE lajur\.([a-zA-Z_0-9]+)\(',private)
 if len(tables)!=17 or len(set(tables))!=17:raise ValueError('Expected exact17 audited private asset tables')
 names=re.findall(r'CREATE(?: OR REPLACE)? FUNCTION lajur\.([a-zA-Z_0-9]+)\(',private)
 if len(names)!=len(set(names)):raise ValueError('Unexpected duplicate private function')
 revoke=[]
 for name in names:
  revoke.append("FOR f IN SELECT oid::regprocedure::text sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='"+name+"'LOOP EXECUTE 'REVOKE ALL ON FUNCTION '||f.sig||' FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b';END LOOP;")
 readable=[n for n in tables if n not in('request_aset_kandidat','profil_nonstok_kandidat','profil_susut_posting_kandidat')]+['profil_akun_aset62']
 acl="DO $private_acl62$ DECLARE f record;BEGIN\n"+'\n'.join(revoke)+'\nEND $private_acl62$;\n'
 acl+='GRANT SELECT ON '+','.join('lajur.'+n for n in readable)+' TO lajur_pilot_a,lajur_pilot_b;\n'
 pre="""-- Formal0062 Aset Tetap; source adoption plus explicit canonical adapters.
-- No historical row/backfill, fiscal policy, scheduling or external integration.
SET LOCAL ROLE postgres;
DO $preflight62$
BEGIN
 IF to_regclass('lajur.request_aset_kandidat')IS NOT NULL OR to_regclass('lajur.profil_akun_aset62')IS NOT NULL
 OR lajur.registri_rekonsiliasi_bank61()IS DISTINCT FROM'bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53' THEN
 RAISE EXCEPTION 'Exact complete0061 and absent62 footprint required';END IF;
 IF EXISTS(SELECT FROM lajur.kas_bank_permintaan b JOIN lajur.jurnal j ON(j.perusahaan_id,j.permintaan_id)=(b.perusahaan_id,b.kunci))THEN
 RAISE EXCEPTION 'Existing bank/canonical request collision requires investigation; no history rewritten';END IF;
END $preflight62$;
SET LOCAL ROLE lajur_pilot_owner;
"""
 # Profile and nonce functions are PL/pgSQL; their referenced private objects
 # already exist when execution is first possible after this atomic install.
 result=pre+private+'\n'+(FORMAL/'profile62.sql').read_text()+'\n'+(FORMAL/'number62.sql').read_text()+'\n'+(FORMAL/'nonce62.sql').read_text()
 result+='\n'+shared_bridge(shared_rows)+'\n'+classifier()+'\n'+acl+'\n'+registry()+'\n'+wrappers()
 result+='\nALTER TABLE lajur.event_nonstok_kandidat VALIDATE CONSTRAINT bukti_pengakuan_baru;\n'
 return result

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--shared-source',required=True,help='Saved exact61 pg_proc source; never a data dump')
 parser.add_argument('--output',required=True)
 args=parser.parse_args();rows=json.loads(Path(args.shared_source).read_text())
 raw=install_sql(rows).encode();Path(args.output).write_bytes(raw)
 print(json.dumps(dict(status='FORMAL62_RENDERED_NOT_INSTALLED',bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),tables=19,public_rpcs=len(RPCS)+2)))
