"""Install one ledger index atomically; retain reader31 and all canonical writers."""
import hashlib
import re

from migrasi_kontak import ROOT, core_guard, main
from migrasi_koreksi_penerimaan import _check
from migrasi_pembelian_barang import constants

VERSION = '0032_indeks_buku_besar'
INDEX = 'baris_jurnal_perusahaan_akun_nilai_idx'
EXPECTED_BASE = '0fe37d6d51fc333a25c49cecd8627052c722fb50b5f8d43f05820e45cd7da60f'  # Independent schema31 pin, receipt1843b0cb.
INDEX_DEFINITION = ('CREATE INDEX ' + INDEX + ' ON lajur.baris_jurnal USING btree '
                    '(perusahaan_id, akun) INCLUDE (debit, kredit)')

# Logical metadata only: no row counts, statistics, physical OIDs or visibility-map
# state. Ignore this migration's named index, then validate it separately below.
BASE_CATALOG = f"""
WITH r AS (SELECT * FROM pg_class WHERE oid=to_regclass('lajur.baris_jurnal')),
fks AS (SELECT oid FROM pg_constraint WHERE conrelid=(SELECT oid FROM r) AND contype='f'),
body AS (SELECT jsonb_build_object(
 'relation',jsonb_build_array(pg_get_userbyid(r.relowner),r.relkind,r.relpersistence,
   r.relrowsecurity,r.relforcerowsecurity,r.reloptions,
   CASE WHEN r.reltablespace=0 THEN NULL ELSE (SELECT spcname FROM pg_tablespace WHERE oid=r.reltablespace) END),
 'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,
   pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type,pg_get_userbyid(a.grantor))
   FROM aclexplode(coalesce(r.relacl,acldefault('r',r.relowner))) a),
 'columns',(SELECT jsonb_agg(jsonb_build_array(a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),
   a.attnotnull,a.attisdropped,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),
   CASE WHEN a.attcollation=0 THEN NULL ELSE (SELECT n.nspname||'.'||c.collname FROM pg_collation c
     JOIN pg_namespace n ON n.oid=c.collnamespace WHERE c.oid=a.attcollation) END,
   (SELECT jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END,
     pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable) ORDER BY CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END,x.privilege_type,pg_get_userbyid(x.grantor)) FROM aclexplode(a.attacl) x)) ORDER BY a.attnum)
   FROM pg_attribute a LEFT JOIN pg_attrdef d ON (d.adrelid,d.adnum)=(a.attrelid,a.attnum)
   WHERE a.attrelid=r.oid AND a.attnum>0),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(c.conname,c.contype,c.condeferrable,c.condeferred,
   c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true)) ORDER BY c.conname)
   FROM pg_constraint c WHERE c.conrelid=r.oid),
 'indexes',(SELECT jsonb_agg(jsonb_build_array(pg_get_indexdef(i.indexrelid),i.indisunique,i.indisprimary,
   i.indisvalid,i.indisready,i.indislive) ORDER BY pg_get_indexdef(i.indexrelid))
   FROM pg_index i JOIN pg_class x ON x.oid=i.indexrelid
   WHERE i.indrelid=r.oid AND x.relname<>'{INDEX}'),
 'policies',(SELECT jsonb_agg(jsonb_build_array(p.polname,p.polcmd,p.polpermissive,
   (SELECT jsonb_agg(CASE WHEN x=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x) END ORDER BY CASE WHEN x=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x) END) FROM unnest(p.polroles) x),
   pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid)) ORDER BY p.polname)
   FROM pg_policy p WHERE p.polrelid=r.oid),
 'triggers',(SELECT jsonb_agg(v ORDER BY v::text) FROM (
   SELECT jsonb_build_array(n.nspname,c.relname,CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END,
     pn.nspname,p.proname,oidvectortypes(p.proargtypes),t.tgtype,t.tgenabled,t.tgisinternal,
     t.tgdeferrable,t.tginitdeferred,t.tgattr::text,encode(t.tgargs,'hex'),k.conname,
     CASE WHEN t.tgisinternal THEN NULL ELSE pg_get_triggerdef(t.oid,true) END) v
   FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
   JOIN pg_proc p ON p.oid=t.tgfoid JOIN pg_namespace pn ON pn.oid=p.pronamespace
   LEFT JOIN pg_constraint k ON k.oid=t.tgconstraint
   WHERE t.tgrelid=r.oid OR t.tgconstraint IN (SELECT oid FROM fks)) x)
 ) AS value FROM r)
SELECT encode(sha256(convert_to(value::text,'UTF8')),'hex') FROM body
"""
INDEX_READY = f"""SELECT EXISTS (
 SELECT FROM pg_index i JOIN pg_class x ON x.oid=i.indexrelid
 JOIN pg_namespace n ON n.oid=x.relnamespace JOIN pg_am a ON a.oid=x.relam
 WHERE n.nspname='lajur' AND x.relname='{INDEX}' AND x.relkind='i' AND x.relpersistence='p'
 AND x.relowner='lajur_pilot_owner'::regrole AND x.relacl IS NULL AND x.reloptions IS NULL AND x.reltablespace=0
 AND i.indrelid='lajur.baris_jurnal'::regclass AND a.amname='btree'
 AND i.indnatts=4 AND i.indnkeyatts=2 AND NOT i.indisunique AND NOT i.indisprimary
 AND NOT i.indisexclusion AND NOT i.indisclustered AND NOT i.indisreplident AND NOT i.indnullsnotdistinct
 AND i.indimmediate AND i.indisvalid AND i.indisready AND i.indislive
 AND i.indpred IS NULL AND i.indexprs IS NULL
 AND pg_get_indexdef(i.indexrelid)='{INDEX_DEFINITION}')"""


def prior_migrations():
    paths = sorted(p for p in (ROOT / 'migrations').glob('*.sql') if 4 <= int(p.name[:4]) <= 31)
    if [int(p.name[:4]) for p in paths] != list(range(4, 32)):
        raise ValueError('Exactly one source per migration0004–0031 is required')
    return [(p.stem, hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]


def validated_pin():
    if not re.fullmatch('[0-9a-f]{64}', EXPECTED_BASE) or EXPECTED_BASE == '0' * 64:
        raise ValueError('Pin intact journal metadata independently before rendering migration0032')
    return EXPECTED_BASE


def migration():
    pinned = validated_pin()
    expected = ','.join(f"('{version}','{digest}')" for version, digest in prior_migrations())
    payload = (ROOT / 'migrations' / f'{VERSION}.sql').read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    c = constants('penjualan_barang_gate.py')
    ready31 = f"({c['ROLES']}) AND ({c['CATALOG']})='{c['EXPECTED']}'"
    journal = _check('faktur_hapus_gate.py')
    return core_guard() + f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
 IF EXISTS (WITH expected(versi,sha256) AS (VALUES {expected}), observed AS
 (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) x)
 THEN RAISE EXCEPTION 'Prasyarat indeks Buku Besar tidak sesuai'; END IF;
 IF ({ready31}) IS DISTINCT FROM true OR ({journal}) IS DISTINCT FROM true
 OR ({BASE_CATALOG}) IS DISTINCT FROM '{pinned}'
 THEN RAISE EXCEPTION 'Metadata jurnal/reader31 tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS (SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_ledger_index32 \\gset
\\if :install_ledger_index32
DO $footprint$
BEGIN
 IF to_regclass('lajur.{INDEX}') IS NOT NULL
 THEN RAISE EXCEPTION 'Nama indeks sudah terpakai tanpa registry0032; hentikan'; END IF;
END $footprint$;
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES ('{VERSION}','{digest}');
\\endif
DO $metadata$
BEGIN
 IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR ({BASE_CATALOG}) IS DISTINCT FROM '{pinned}' OR ({INDEX_READY}) IS DISTINCT FROM true
 OR ({ready31}) IS DISTINCT FROM true OR ({journal}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Indeks/registry/metadata jurnal0032 tidak sesuai'; END IF;
END $metadata$;
COMMIT;
\\echo LAJUR_MIGRATION_0032_INDEKS_BUKU_BESAR_OK
"""


if __name__ == '__main__':
    main(migration)
