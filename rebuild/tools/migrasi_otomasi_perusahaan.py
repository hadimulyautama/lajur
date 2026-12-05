"""Install company automation41 only under the scoped backup/drain operator."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_nomor_jurnal import literals
from migrasi_penanggung_biaya_dimuka import literal,condition
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0041_otomasi_perusahaan'

def migration():
    import sys
    sys.path.insert(0,str(ROOT))
    from app import biaya_dimuka_penanggung_gate as prior,otomasi_perusahaan_gate as successor,nomor_jurnal_gate as numbers
    new=literals('otomasi_perusahaan_gate.py');raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if new['MIGRATION_SHA']!=digest or not successor.pinned():raise ValueError('Company41 pins are not reviewed')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=40)
    if len(paths)!=37:raise ValueError('Unexpected prior registry')
    expected=','.join('('+literal(p.stem)+','+literal(hashlib.sha256(p.read_bytes()).hexdigest())+')'for p in paths)
    before=' OR\n'.join(condition(successor.ROLES if q==numbers.ROLES else q,p,v)for q,p,v in prior.checks())
    after=' OR\n'.join(condition(q,p,v)for q,p,v in successor.checks())
    # Fixed transport group belongs to the migration transaction, after backup;
    # company LOGINs/credentials are provisioned explicitly in a later phase.
    group="""DO $group41$ BEGIN
 IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='lajur_automation_executor')THEN
  CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
 END IF;
END $group41$;
SET LOCAL ROLE lajur_pilot_owner;"""
    guard=core_guard().replace('SET LOCAL ROLE lajur_pilot_owner;',group)
    return guard+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF EXISTS(WITH expected(versi,sha256)AS(VALUES {expected}),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum company41 berbeda';END IF;
END $registry$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}')AS install_company41 \gset
\if :install_company41
DO $prior$
BEGIN
 IF({new['FOOTPRINT']})IS DISTINCT FROM false OR {before}
 THEN RAISE EXCEPTION 'Prasyarat40 atau footprint41 tidak sesuai';END IF;
END $prior$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\endif
DO $after$
BEGIN
 IF {after}OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}'OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL company41 tidak sesuai';END IF;
END $after$;
COMMIT;
\echo LAJUR_MIGRATION_0041_OTOMASI_PERUSAHAAN_OK
"""
if __name__=='__main__':main(migration)
