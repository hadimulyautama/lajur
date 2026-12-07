"""Pure59 surgical-tail generator. Never imports app, psycopg or opens a DB.

The handwritten private-helper prefix lives in source0059. This file derives
only exact five before/after bodies from frozen0058 and seals runtime patches
with SHA256 and pg_proc attribute/OID equality. --write only refreshes0059 tail.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'migrations/0058_biaya_berulang.sql'
TARGET=ROOT/'migrations/0059_biaya_berulang_ppn.sql'
BASE_SHA='f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'
MARKER='-- GENERATED PATCHES59: source58 SHA/anchor/OID/ACL preserving successors.\n'


def sha(value):return hashlib.sha256(value.encode()).hexdigest()


def old_body(name):
    data=BASE.read_bytes()
    if hashlib.sha256(data).hexdigest()!=BASE_SHA:raise ValueError('Frozen58 source differs')
    text=data.decode();marker='CREATE FUNCTION lajur.'+name+'('
    if text.count(marker)!=1:raise ValueError('Unique58 definition required')
    return text.split(marker,1)[1].split('AS $$',1)[1].split('$$;',1)[0]


def replace_once(source,old,new):
    if source.count(old)!=1:raise ValueError('Surgical59 anchor count differs')
    return source.replace(old,new)


def specifications():
    patches=[]
    signature='lajur.normalisasi_biaya_berulang58(jsonb)'
    old=old_body('normalisasi_biaya_berulang58')
    new=replace_once(old,"BEGIN\n IF jsonb_typeof(p)","BEGIN\n IF p?'kontrak'THEN RETURN lajur._normalisasi_biaya_berulang59(p);END IF;\n IF jsonb_typeof(p)")
    patches.append((signature,'normalizer',old,new,False,'i'))

    signature='lajur._cek_template_biaya58(uuid,jsonb)'
    old=old_body('_cek_template_biaya58')
    new=replace_once(old,'BEGIN\n FOR i IN',"BEGIN\n IF EXISTS(SELECT FROM jsonb_array_elements(p_item) AS entry(value) WHERE entry.value->>'mode_pajak'<>'tanpa_pajak')THEN\n  PERFORM lajur._cek_template_biaya_berulang59(t,p_item);RETURN;END IF;\n FOR i IN")
    patches.append((signature,'template',old,new,True,'s'))

    signature='lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)'
    old=old_body('jalankan_biaya_berulang58')
    new=replace_once(old,'rows:=lajur._isian_biaya_berulang58(s.item,hari);','rows:=lajur._isian_biaya_berulang59(t,s.item,hari);')
    new=replace_once(new,"  EXCEPTION\n   WHEN unique_violation", "  EXCEPTION\n   WHEN SQLSTATE 'P0059' THEN state:='gagal';reason:='pajak';journal:=NULL;rows:=NULL;terposting:='[]';\n   WHEN unique_violation")
    anchor="    ELSIF message IN('Akun atau nilai jurnal tidak valid','Akun beban item tidak tersedia')THEN reason:='akun';"
    insert="""    ELSIF s.payload->>'kontrak'='59'AND message IN(
     'Isi referensi bukti dan perlakuan PPN item','Versi PPN pembelian tidak tersedia atau ambigu',
     'Katalog PPN pembelian tidak aktif','Versi PPN umum tidak efektif atau tidak didukung pada tanggal ini',
     'Akun PPN Masukan tidak tersedia')THEN reason:='pajak';rows:=NULL;
"""+anchor
    new=replace_once(new,anchor,insert)
    patches.append((signature,'execution',old,new,True,'v'))

    signature='lajur.jaga_pelaksanaan_biaya_berulang58()'
    old=old_body('jaga_pelaksanaan_biaya_berulang58')
    anchor='  BEGIN rows:=lajur._isian_biaya_berulang58(s.item,hari);'
    new=replace_once(old,anchor,"""  BEGIN
   IF s.payload->>'kontrak'='59'THEN
    rows:=lajur._bukti_isian_biaya_berulang59(t,s.item,hari,NEW.snapshot->'isian',NEW.jenis,NEW.alasan);
   ELSE rows:=lajur._isian_biaya_berulang58(s.item,hari);END IF;""")
    start=' FOR i IN SELECT value FROM jsonb_array_elements(actual)LOOP\n'
    stop="   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai atau perlakuan item Biaya Berulang berbeda dari template';END IF;\n END LOOP;"
    before=start+old.split(start,1)[1].split(stop,1)[0]+stop
    after=""" IF s.payload->>'kontrak'='59'THEN
  PERFORM lajur._bukti_item_ppn_biaya_berulang59(t,s.item,rows,actual,hari,s.referensi);
 ELSE
"""+before+'\n END IF;'
    new=replace_once(new,before,after)
    start=' WITH lines AS(\n'
    stop='INTO expected_lines FROM lines x;'
    before=start+old.split(start,1)[1].split(stop,1)[0]+stop
    after=""" IF s.payload->>'kontrak'='59'THEN
  expected_lines:=lajur._baris_ppn_biaya_berulang59(t,doc);
 ELSE
"""+before+'\n END IF;'
    new=replace_once(new,before,after)
    patches.append((signature,'proof',old,new,True,'v'))

    signature='lajur.status_biaya_berulang58(uuid)'
    old=old_body('status_biaya_berulang58')
    new=replace_once(old,"'cakupan','Bayar Nanti tanpa PPN'","'cakupan',CASE WHEN s.payload->>'kontrak'='59'THEN'Bayar Nanti dengan PPN per item'ELSE'Bayar Nanti tanpa PPN'END")
    patches.append((signature,'status',old,new,True,'s'))
    return patches


def patch_sql(spec):
    signature,label,old,new,secdef,volatility=spec
    if old==new:raise ValueError('Patch must have an actual delta')
    before=sha(old);after=sha(new);delimiter='$body59_'+label+'$'
    if delimiter in new:raise ValueError('Unsafe body delimiter')
    return f"""-- {signature}: {before} -> {after}
DO $patch59_{label}$
DECLARE src text;definition text;before_attrs jsonb;after_src text;after_attrs jsonb;
 replacement text:={delimiter}{new}{delimiter};
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('{signature}')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef={str(secdef).lower()} AND p.provolatile='{volatility}'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')AND p.prokind='f';
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'{before}'
 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor Biaya Berulang59 {label} berbeda';END IF;
 definition:=replace(definition,src,replacement);EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('{signature}');
 IF after_src IS DISTINCT FROM replacement OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'{after}'THEN
 RAISE EXCEPTION 'Kontrak Biaya Berulang59 {label} berubah di luar prosrc';END IF;
END $patch59_{label}$;
"""


CONSTRAINT=r"""DO $reason59$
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
"""


def render():
    source=TARGET.read_text()
    if source.count(MARKER)!=1:raise ValueError('Unique59 generated marker required')
    return source.split(MARKER,1)[0]+MARKER+CONSTRAINT+'\n'+'\n'.join(map(patch_sql,specifications()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true');args=p.parse_args()
    result=render()
    if args.write:TARGET.write_text(result)
    else:print(result,end='')
