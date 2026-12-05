"""Install full correction39 only after compatible reader/drain and verified restore."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_nomor_jurnal import literals
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
VERSION='0039_koreksi_biaya_dimuka'

def literal(value):
    if type(value)is bool:return 'true'if value else 'false'
    if isinstance(value,str):return "'"+value.replace("'","''")+"'"
    if isinstance(value,(tuple,list)):return 'ARRAY['+','.join(literal(v)for v in value)+']::text[]'
    raise ValueError('Unsupported static check literal')

def condition(query,params,expected):
    for value in params or ():
        if '%s'not in query:raise ValueError('Missing static placeholder')
        query=query.replace('%s',literal(value),1)
    if '%s'in query:raise ValueError('Unbound static check')
    return '('+query+') IS DISTINCT FROM '+literal(expected)

def migration():
    import sys
    sys.path.insert(0,str(ROOT))
    from app import biaya_dimuka_gate as prior,biaya_dimuka_koreksi_gate as successor,nomor_jurnal_gate as numbers
    new=literals('biaya_dimuka_koreksi_gate.py');raw=(ROOT/'migrations'/f'{VERSION}.sql').read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if new['MIGRATION_SHA']!=digest or any(new[k]=='0'*64 for k in('EXPECTED','PREPAID38_AFTER','NUMBER37_AFTER')):
        raise ValueError('Correction39 SQL/catalog pins do not match reviewed migration')
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=38)
    if len(paths)!=35:raise ValueError('Unexpected prior registry')
    expected=','.join('('+literal(p.stem)+','+literal(hashlib.sha256(p.read_bytes()).hexdigest())+')'for p in paths)
    before=' OR\n'.join(condition(q,p,v)for q,p,v in prior.checks())
    after=' OR\n'.join(condition(q,p,new['NUMBER37_AFTER']if q==numbers.CATALOG else new['PREPAID38_AFTER']if q==prior.CATALOG else v)for q,p,v in prior.checks())
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry$
BEGIN
 IF EXISTS(WITH expected(versi,sha256) AS(VALUES {expected}), observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum correction39 berbeda';END IF;
END $registry$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_correction39 \\gset
\\if :install_correction39
DO $prior$
BEGIN
 IF({new['FOOTPRINT']}) IS DISTINCT FROM false OR {before}
 THEN RAISE EXCEPTION 'Prasyarat38 atau footprint39 tidak sesuai';END IF;
END $prior$;
{raw.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $after$
BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
 OR({new['CATALOG']}) IS DISTINCT FROM '{new['EXPECTED']}' OR {after}
 OR({BASE_CATALOG}) IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY}) IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL correction39 tidak sesuai';END IF;
END $after$;
COMMIT;
\\echo LAJUR_MIGRATION_0039_KOREKSI_BIAYA_DIMUKA_OK
"""
if __name__=='__main__':main(migration)
