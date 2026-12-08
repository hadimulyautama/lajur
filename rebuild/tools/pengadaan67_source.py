"""Render the bounded nonposting purchasing successor; frozen migrations stay exact."""
from pathlib import Path
import hashlib
from aset64_source import definition, once, body
ROOT=Path(__file__).resolve().parents[1]
VERSION='0067_pengadaan_barang_komersial'
PRIOR='80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba'
def source(n):
 p=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'));assert len(p)==1
 if n==66:assert hashlib.sha256(p[0].read_bytes()).hexdigest()==PRIOR
 return p[0].read_text()
def original(name):
 for n in (66,65):
  if ('FUNCTION lajur.'+name+'(')in source(n):return definition(source(n),name)
 raise AssertionError(name)
def normalize():
 f=original('_isian_dokumen_pembelian65')
 return once(f,"BEGIN\n IF jsonb_typeof(p)","BEGIN\n IF p?'tujuan'THEN RETURN lajur._isian_barang_pengadaan67(p);END IF;\n IF jsonb_typeof(p)")
def snapshot():
 f=original('_snapshot_dokumen_pembelian65')
 return once(f,'BEGIN\n SELECT * INTO STRICT supplier',"BEGIN\n IF p?'tujuan'THEN RETURN lajur._snapshot_barang_pengadaan67(t,p,NULL);END IF;\n SELECT * INTO STRICT supplier")
def tax():
 f=original('_pajak_item_pembelian66')
 old=" IF p_mode='termasuk'THEN vat:=round(p_nilai::numeric*v.tarif/(100+v.tarif));net:=p_nilai-vat;ELSE vat:=round(p_nilai::numeric*v.tarif/100);END IF;"
 return once(f,old," SELECT(x->>'neto')::numeric,(x->>'ppn')::numeric INTO net,vat FROM(SELECT lajur._ppn_angka67(p_nilai,v.tarif,p_mode)x)s;")
def writer():
 f=original('simpan_dokumen_pembelian65')
 f=once(f,'fresh boolean;source_id uuid;','fresh boolean;source_id uuid;purpose text;source_purpose text;')
 needle=' IF p_rev>0 AND('
 f=once(f,needle,""" IF p_rev>0 THEN
  purpose:=lajur._tujuan_dokumen_pengadaan67(t,p_id);
  IF(CASE WHEN p_raw?'tujuan'THEN p_raw->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tujuan dokumen tidak dapat diubah';END IF;
 ELSIF p_sumber IS NULL THEN
  purpose:=CASE WHEN p_raw?'tujuan'THEN p_raw->>'tujuan'ELSE'aset'END;
  IF purpose IS NULL OR purpose NOT IN('stok','aset')OR(p_raw?'tujuan'AND purpose<>'stok')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tujuan dokumen tidak sah';END IF;
 END IF;
 IF purpose='stok'AND p_jenis NOT IN('penawaran','pesanan')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tahap barang ini hanya Penawaran dan Pemesanan tanpa posting';END IF;
"""+needle)
 needle="  SELECT * INTO STRICT src FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_sumber);"
 f=once(f,needle,needle+"""
  source_purpose:=lajur._tujuan_dokumen_pengadaan67(t,src.dokumen_id);purpose:=source_purpose;
  IF(CASE WHEN p_raw?'tujuan'THEN p_raw->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tujuan Pesanan harus sama dengan Penawaran';END IF;""")
 f=once(f,"p_raw-ARRAY['tanggal','referensi']::text[]<>'{}'::jsonb","p_raw-(CASE WHEN purpose='stok'THEN ARRAY['tanggal','referensi','tujuan','_pratinjau']ELSE ARRAY['tanggal','referensi']END)::text[]<>'{}'::jsonb")
 needle="  -- Exact commercial source copied, including per-line optional descriptions and prices."
 f=once(f,needle,"""  IF purpose='stok'THEN
   PERFORM lajur._kunci_barang_pengadaan67(t,isi);
   IF EXISTS(SELECT FROM jsonb_array_elements(src.snapshot->'item')i WHERE NOT EXISTS(
    SELECT FROM lajur.produk m WHERE(m.perusahaan_id,m.id)=(t,(i->'isian'->>'produk')::uuid)AND m.aktif AND m.dibeli AND m.jenis='barang'))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang sumber tidak lagi aktif atau dapat dibeli';END IF;
  END IF;
"""+needle)
 old="   snap:=lajur._snapshot_dokumen_pembelian65(t,isi);state:=CASE WHEN p_jenis IN('pesanan','pembelian')THEN'disetujui'ELSE'tercatat'END;"
 new="""   IF purpose='stok'THEN
    PERFORM lajur._kunci_barang_pengadaan67(t,isi);
    snap:=lajur._snapshot_barang_pengadaan67(t,isi,CASE WHEN prior.snapshot?'asal_penawaran'THEN prior.snapshot ELSE NULL END);
    isi:=snap->'isian';
   ELSE snap:=lajur._snapshot_dokumen_pembelian65(t,isi);END IF;
   state:=CASE WHEN p_jenis IN('pesanan','pembelian')THEN'disetujui'ELSE'tercatat'END;"""
 f=once(f,old,new)
 needle="    -- Source remains historical even when a permitted order edit changes commercial terms."
 f=once(f,needle,"""    IF purpose='stok'AND(SELECT jsonb_agg(jsonb_build_array(x->'isian'->>'id',x->'produk_referensi')ORDER BY x->'isian'->>'id')FROM jsonb_array_elements(snap->'item')x)
    IS DISTINCT FROM(SELECT jsonb_agg(jsonb_build_array(x->'isian'->>'id',x->'produk_referensi')ORDER BY x->'isian'->>'id')FROM jsonb_array_elements(prior.snapshot->'item')x)THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang, satuan dan jumlah dasar Pesanan harus tetap mengikuti sumber';END IF;
"""+needle)
 f=once(f,' IF p_rev=0 THEN\n  yr:=',""" IF purpose='stok'AND p_raw?'_pratinjau'AND(p_raw->>'_pratinjau'IS NULL OR p_raw->>'_pratinjau'!~'^[0-9a-f]{64}$'
 OR p_raw->>'_pratinjau'IS DISTINCT FROM encode(sha256(convert_to(snap::text,'UTF8')),'hex'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak dokumen berubah; periksa pratinjau terbaru sebelum Simpan';END IF;
 IF p_rev=0 THEN
  yr:=""")
 return f

def guard():
 f=original('jaga_dokumen_pembelian65')
 f=once(f,'n integer;amount numeric;','n integer;amount numeric;purpose text;')
 needle=' IF NEW.revisi=1 THEN'
 f=once(f,needle,""" purpose:=lajur._tujuan_dokumen_pengadaan67(t,NEW.dokumen_id);
 IF(CASE WHEN NEW.snapshot?'tujuan'THEN NEW.snapshot->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose
 OR(CASE WHEN NEW.snapshot->'isian'?'tujuan'THEN NEW.snapshot->'isian'->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose
 OR(CASE WHEN NEW.payload->'isian'?'tujuan'THEN NEW.payload->'isian'->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose
 OR(purpose='stok'AND(root.jenis NOT IN('penawaran','pesanan')OR NEW.snapshot->>'kontrak_komersial'IS DISTINCT FROM'67'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tujuan dan kontrak setiap versi harus sama dengan dokumen awal';END IF;
"""+needle)
 f=once(f,'OR i.jumlah_minor<>round(i.jumlah*i.harga*100)OR i.produk_id',"""OR(purpose='aset'AND i.jumlah_minor<>round(i.jumlah*i.harga*100))
  OR(purpose='stok'AND((x.v->'komersial'->>'nilai_input')::numeric IS DISTINCT FROM round(i.jumlah*i.harga*100)
   OR i.jumlah_minor IS DISTINCT FROM(x.v->'komersial'->>'bruto')::numeric
   OR x.v->'produk_referensi'->>'id'IS DISTINCT FROM i.produk_id::text
   OR(x.v->'produk_referensi'->>'jumlah_dasar')::numeric IS DISTINCT FROM lajur.konversi_jumlah_stok26(i.jumlah,(x.v->'produk_referensi'->>'rasio_satuan')::numeric,(x.v->'produk_referensi'->>'rasio_dasar')::numeric)
   OR(x.v->'komersial'->>'belum_ditetapkan')::boolean IS DISTINCT FROM(i.snapshot->'isian'->>'mode_pajak'='belum_ditetapkan')
   OR(NOT(x.v->'komersial'->>'belum_ditetapkan')::boolean AND(x.v->'komersial'->>'neto')::numeric+(x.v->'komersial'->>'ppn')::numeric IS DISTINCT FROM i.jumlah_minor)))
  OR i.produk_id""")
 return f

def asset_guard(name):
 f=original(name)
 scope="p_scope='dokumen'AND "if name in('_snapshot_uang_muka_pengadaan65','_simpan_uang_muka_pengadaan65')else''
 arg='p_root'if scope else('p_tagihan'if name=='_sumber_tagihan_pembelian65'else'p_doc')
 tenant='p_t'if name=='_sumber_tagihan_pembelian65'else't'
 text="\n IF "+scope+f"lajur._tujuan_dokumen_pengadaan67({tenant},{arg})<>'aset'THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;"
 if name=='_sumber_tagihan_pembelian65':
  # Scope by canonical invoice registry, never by a coincident document UUID.
  text=text.replace('p_t,p_tagihan','p_t,r.aset_dokumen_id')
  return once(f," ELSIF r.jenis='aset'THEN", " ELSIF r.jenis='aset'THEN"+text)
 needle=(' SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();'if name=='_pembayaran_grup_pembelian65'else' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();')
 return once(f,needle,needle+text)

def registry():
 rows=[]
 for n in range(4,67):
  p=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'));assert len(p)==1
  rows.append("('%s','%s')"%(p[0].stem,hashlib.sha256(p[0].read_bytes()).hexdigest()))
 return """CREATE FUNCTION lajur.registri_pengadaan67()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0067_pengadaan_barang_komersial'AND(SELECT count(*)FROM lajur.migrasi_modul)=64
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES %s),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0067_pengadaan_barang_komersial')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_pengadaan67()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_pengadaan67()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_ppn_aset66()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT '%s'::text WHERE lajur.registri_pengadaan67()IS NOT NULL
$$;
"""%(','.join(rows),PRIOR)

def replacements():
 rows=[('_isian_dokumen_pembelian65',normalize()),('_snapshot_dokumen_pembelian65',snapshot()),('simpan_dokumen_pembelian65',writer()),('jaga_dokumen_pembelian65',guard()),('_pajak_item_pembelian66',tax())]
 for name in ('simpan_penerimaan_pembelian65','_snapshot_keuangan_pembelian65','simpan_keuangan_pembelian65','_snapshot_uang_muka_pengadaan65','_simpan_uang_muka_pengadaan65','_pembayaran_grup_pembelian65','_sumber_tagihan_pembelian65'):
  rows.append((name,asset_guard(name)))
 return rows

def render():
 rows=replacements();checks=[]
 # Exact function bodies, not a permissive version marker alone.
 for name,_ in rows:
  f=original(name);signature=f.split('FUNCTION lajur.',1)[1].split('RETURNS',1)[0].strip()
  # Named argument declarations are unsuitable for to_regprocedure; compare name's sole overload.
  checks.append("(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='%s')IS DISTINCT FROM'%s'"%(name,hashlib.sha256(body(f).encode()).hexdigest()))
 pre="""-- Nonposting goods purchasing67. Apply only sealed, backed-up successor operator.
SET LOCAL ROLE postgres;
DO $pre67$BEGIN
 IF lajur.registri_ppn_aset66()IS DISTINCT FROM'%s'OR to_regprocedure('lajur.registri_pengadaan67()')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0067%%')OR %s THEN RAISE EXCEPTION 'Exact66 source and absent67 required';END IF;
END $pre67$;
SET LOCAL ROLE lajur_pilot_owner;
"""%(PRIOR,' OR '.join(checks))
 helpers='\n'.join((ROOT/'qa/pengadaan67'/n).read_text()for n in ('pure_tax.sql','barang_helpers.sql','preview_helpers.sql'))
 return pre+helpers+'\n'+'\n\n'.join(f for _,f in rows)+'\n'+registry()
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();raw=render().encode();Path(a.output).write_bytes(raw);print(hashlib.sha256(raw).hexdigest(),len(raw))
