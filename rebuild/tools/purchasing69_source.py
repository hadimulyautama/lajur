"""Pure source assembly for69. No database/ACL operation occurs on import.

The module checksum covers BOTH reviewed SQL fragments and the registry/grant
tail below. No marker hashes itself. Installation still requires the sealed
predecessor/successor maintenance protocol, backup and restore.
"""
from pathlib import Path
import hashlib
from migrasi_kontak import ROOT
from migrasi_penanggung_biaya_dimuka import literal

VERSION='0069_penyelesaian_pembelian'
PRIOR_VERSION='0068_penerimaan_barang'
PRIOR_SHA='e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84'

def predecessor():
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if p.name[:4].isdigit()and 4<=int(p.name[:4])<=67)
    paths.append(ROOT.parent/'backend/migrations/0068_penerimaan_barang.sql')
    rows=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths]
    if [int(row[0][:4])for row in rows]!=list(range(4,69))or rows[-1]!=[PRIOR_VERSION,PRIOR_SHA]:
        raise ValueError('Exact source4..68 required')
    return paths,rows

def registry(rows):
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in rows)
    return """
-- Only these three accounting RPCs are public. Internal helpers/tables remain
-- private. Same genuine-principal roles as Receiving68, no role impersonation.
GRANT EXECUTE ON FUNCTION lajur.pratinjau_penyelesaian_pembelian69(jsonb),
 lajur.simpan_penyelesaian_pembelian69(jsonb),lajur.baca_penyelesaian_pembelian69(text,jsonb)
 TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.registri_penyelesaian69()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0069_penyelesaian_pembelian'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=66
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0069_penyelesaian_pembelian')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_penyelesaian69()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_penyelesaian69()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- Older68 callers retain their exact return value only when the complete69
-- source registry is valid. Python readiness additionally pins metadata.
CREATE OR REPLACE FUNCTION lajur.registri_penerimaan68()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT CASE WHEN lajur.registri_penyelesaian69()~'^[0-9a-f]{64}$'
 THEN '"""+PRIOR_SHA+"""'::text END
$$;
"""

def assembled():
    paths,rows=predecessor()
    root=ROOT.parent/'backend/migrations'
    fragments=[root/'0069_penyelesaian_pembelian.sql',root/'0069_penyelesaian_pembelian_baca.sql']
    raw='\n'.join(p.read_text()for p in fragments)+'\n'+registry(rows)
    return raw,[VERSION,hashlib.sha256(raw.encode()).hexdigest()],paths,rows

if __name__=='__main__':
    _,module,_,_=assembled()
    print(module[0],module[1])
