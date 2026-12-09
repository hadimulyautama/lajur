"""Bounded70 source assembly. No database operation, ACL or installer on import.

Only the effective67 shared financial writer gains one validated goods scope.
All existing asset-scope branches and their public guards remain byte-for-byte.
"""
from pathlib import Path
import hashlib
from aset64_source import definition, once
import purchasing69_source as prior
ROOT=Path(__file__).resolve().parents[1]
VERSION='0070_uang_muka_pembelian'
PRIOR_SHA='de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa'
PIN67='7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103'

def shared_writer():
    p,=(ROOT/'migrations').glob('0067_*.sql')
    if hashlib.sha256(p.read_bytes()).hexdigest()!=PIN67:raise ValueError('Exact67 shared writer source required')
    raw=p.read_text()
    f=definition(raw,'_simpan_uang_muka_pengadaan65')
    f=once(f,"p_scope NOT IN('aset_legacy','dokumen')", "p_scope NOT IN('aset_legacy','dokumen','dokumen_barang')")
    f=once(f,' PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;',
        " IF p_scope='dokumen_barang'AND p_aksi='dp'THEN\n  PERFORM pg_advisory_xact_lock(7146099,hashtext(t::text||'/'||(p_data->>'akun_dp')));END IF;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;")
    # The private goods snapshot owns policy; public65 callers still pass their
    # fixed legacy/asset scope, whose guard is unchanged above this condition.
    return f


def registry(rows):
    from migrasi_penanggung_biaya_dimuka import literal
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in rows)
    return """
-- Human RPCs only, matching genuine-principal roles already used by68/69.
-- No automation principal, private helper, table write or bypass is granted.
GRANT EXECUTE ON FUNCTION lajur.pratinjau_uang_muka_pembelian70(jsonb),
 lajur.simpan_uang_muka_pembelian70(jsonb),lajur.batalkan_permintaan_uang_muka70(jsonb),lajur.baca_uang_muka_pembelian70(text,jsonb)
 TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.registri_uang_muka70()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0070_uang_muka_pembelian'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=67
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0070_uang_muka_pembelian')
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$$;
REVOKE ALL ON FUNCTION lajur.registri_uang_muka70()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_uang_muka70()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_penyelesaian69()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT CASE WHEN lajur.registri_uang_muka70()~'^[0-9a-f]{64}$'THEN '"""+PRIOR_SHA+"""'::text END
$$;
"""

def assembled():
    _,module,paths,rows=prior.assembled()
    if module!=[prior.VERSION,PRIOR_SHA]:
        raise ValueError('Exact69 sources required')
    root=ROOT.parent/'backend/migrations'
    names=('0070_uang_muka_pembelian.sql','0070_uang_muka_pembelian_adaptor.sql','0070_uang_muka_pembelian_perintah.sql','0070_uang_muka_pembelian_bukti.sql','0070_uang_muka_pembelian_nonce.sql','0070_uang_muka_pembelian_pemulihan.sql','0070_uang_muka_pembelian_baca.sql')
    raw='\n'.join((root/n).read_text()for n in names)+'\n'+shared_writer()+'\n'+registry(rows+[module])
    return raw,[VERSION,hashlib.sha256(raw.encode()).hexdigest()],paths,rows+[module]

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    raw,module,_,_=assembled();Path(args.output).write_text(raw);print(module[0],module[1],len(raw.encode()))
