"""Render a guarded0016 install. --sql is used only in the disposable synthetic lab."""
import hashlib
import ast
from migrasi_kontak import ROOT,core_guard,main
from migrasi_dokumen_biaya import PRIOR,MODULE
from migrasi_koreksi_item import VERSION as REV
from migrasi_faktur_jasa import VERSION as SALES
from migrasi_ppn_faktur_jasa import VERSION as TAX
from migrasi_koreksi_dokumen import VERSION as EDIT
from migrasi_koreksi_campuran import VERSION as MIXED
VERSION='0016_koreksi_biaya_parsial'


def migration():
    def src(x):return (ROOT/'migrations'/f'{x}.sql').read_bytes()
    expected=','.join(f"('{v}','{hashlib.sha256(src(v)).hexdigest()}')" for v in PRIOR+MODULE+(REV,SALES,TAX,EDIT,MIXED))
    payload=src(VERSION);sha=hashlib.sha256(payload).hexdigest()
    # Read the fixed gate source, never import the app or accept SQL from a request.
    tree=ast.parse((ROOT/'app/dokumen_biaya_parsial_gate.py').read_text())
    constants={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)}
    ready=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='ready')
    call=next(n for n in ast.walk(ready) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='execute')
    verify=ast.literal_eval(call.args[0])
    def array(xs):return 'ARRAY['+','.join("'lajur."+x+"'" for x in xs)+']::text[]'
    for name in ('TABLES','VIEWS','PRIVATE'):verify=verify.replace('%s::text[]',array(constants[name]),1)
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS (VALUES {expected}),observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) x)
 THEN RAISE EXCEPTION 'Prasyarat koreksi parsial tidak sesuai'; END IF;
END $prior$;
SET LOCAL ROLE postgres;
DO $operator$
BEGIN
 IF current_user<>'postgres' OR session_user<>'postgres' OR NOT(SELECT rolsuper FROM pg_roles WHERE rolname=current_user)
 THEN RAISE EXCEPTION 'Operator migrasi tidak sesuai'; END IF;
 IF NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AND EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya k
 JOIN lajur.pembayaran_item_biaya p ON (p.perusahaan_id,p.dokumen_id)=(k.perusahaan_id,k.asal_id))
 THEN RAISE EXCEPTION 'Ancestor legacy memiliki pembayaran; hentikan tanpa infer alokasi'; END IF;
END $operator$;
SET LOCAL ROLE lajur_pilot_owner;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_partial \\gset
\\if :install_partial
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{sha}');
\\endif
SET LOCAL ROLE postgres;
DO $global$
BEGIN
 IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{sha}'
 OR (SELECT count(*) FROM lajur.jangkar_item_biaya)<>(SELECT count(*) FROM lajur.item_dokumen_biaya)
 OR (SELECT count(*) FROM lajur.konteks_pembayaran_biaya)<>(SELECT count(*) FROM lajur.pembayaran_item_biaya)+(SELECT count(*) FROM lajur.koreksi_pembayaran_item)
 OR EXISTS(SELECT FROM lajur.jangkar_item_biaya m LEFT JOIN lajur.jangkar_item_biaya a
 ON (a.perusahaan_id,a.dokumen_id,a.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
 LEFT JOIN lajur.koreksi_dokumen_biaya k ON (k.perusahaan_id,k.pengganti_id)=(m.perusahaan_id,m.dokumen_id)
 WHERE a.dokumen_id IS NULL OR a.akar_id<>m.akar_id OR (a.jangkar_dokumen_id,a.jangkar_urutan)<>(a.dokumen_id,a.urutan)
 OR m.akar_id<>coalesce(k.akar_id,m.dokumen_id))
 OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya p LEFT JOIN lajur.konteks_pembayaran_biaya c
 ON (c.perusahaan_id,c.permintaan_id)=(p.perusahaan_id,p.permintaan_id)
 WHERE (c.jenis,c.pengguna_id,c.jangkar_dokumen_id,c.jangkar_urutan,c.pembayaran_id,c.jurnal_id,c.payload) IS DISTINCT FROM
 ('bayar'::text,p.pengguna_id,p.dokumen_id,p.urutan,p.jurnal_id,p.jurnal_id,jsonb_build_object('tanggal',p.tanggal,'kas',p.akun_kas,'jumlah',p.jumlah)))
 OR EXISTS(SELECT FROM lajur.koreksi_pembayaran_item k LEFT JOIN lajur.konteks_pembayaran_biaya c
 ON (c.perusahaan_id,c.permintaan_id)=(k.perusahaan_id,k.permintaan_id)
 WHERE (c.jenis,c.pengguna_id,c.pembayaran_id,c.jurnal_id,c.payload) IS DISTINCT FROM
 ('balik'::text,k.pengguna_id,k.pembayaran_id,k.jurnal_id,jsonb_build_object('tanggal',k.tanggal,'alasan',k.alasan)))
 OR EXISTS(SELECT FROM lajur.konteks_pembayaran_biaya c JOIN lajur.jangkar_item_biaya m
 ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(c.perusahaan_id,c.dokumen_id,c.urutan)
 JOIN lajur.pembayaran_item_biaya p ON (p.perusahaan_id,p.jurnal_id)=(c.perusahaan_id,c.pembayaran_id)
 WHERE (c.akar_id,c.jangkar_dokumen_id,c.jangkar_urutan) IS DISTINCT FROM (m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan)
 OR (c.jangkar_dokumen_id,c.jangkar_urutan)<>(p.dokumen_id,p.urutan))
 THEN RAISE EXCEPTION 'Integritas backfill/mapping/context0016 tidak sesuai'; END IF;
END $global$;
SET LOCAL ROLE lajur_pilot_owner;
DO $metadata$
BEGIN
 IF ({verify}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata/ACL/guard0016 tidak sesuai'; END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0016_KOREKSI_PARSIAL_OK
"""
if __name__=='__main__':main(migration)
