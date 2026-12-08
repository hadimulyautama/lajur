"""Render the company System successor over immutable, audited cash core62.

Source generation only: no connection, grant installation or worker activation.
"""
from pathlib import Path
import argparse,hashlib,re
ROOT=Path(__file__).resolve().parents[1]
CORE_SHA='0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'

def once(src,a,b):
    if src.count(a)!=1:raise ValueError('Source63 anchor differs: '+a[:120])
    return src.replace(a,b)

def definition(src,name):
    rows=list(re.finditer(r'CREATE (?:OR REPLACE )?FUNCTION lajur\.'+re.escape(name)+r'\(.*?\$\$;',src,re.S))
    if len(rows)!=1:raise ValueError('Source63 function differs: '+name)
    return re.sub(r'^CREATE (?:OR REPLACE )?FUNCTION','CREATE OR REPLACE FUNCTION',rows[0][0])

def registry():
    values=[]
    for n in range(4,63):
        rows=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'))
        if len(rows)!=1:raise ValueError('Successor63 predecessor differs')
        p=rows[0];values.append("('%s','%s')"%(p.stem,hashlib.sha256(p.read_bytes()).hexdigest()))
    return """CREATE FUNCTION lajur.registri_otomasi_aset63()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0063_otomasi_aset'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=60
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES %s),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0063_otomasi_aset')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_otomasi_aset63()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_otomasi_aset63()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._kontrak_aset62()RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF lajur.registri_otomasi_aset63()IS NULL OR to_regclass('lajur.antrean_nomor_jurnal37')IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kontrak otomasi aset dan penomoran kanonis belum siap';END IF;
END $$;
"""%','.join(values)

def render():
    raw=(ROOT/'migrations/0062_aset_tetap.sql').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CORE_SHA:raise ValueError('Frozen core62 differs')
    src=raw.decode();out=["-- Successor63; core62 remains immutable. One combined release72, switches off until verified.\n",
      (ROOT/'qa/aset_tetap/formal63/structure63.sql').read_text(),registry()]
    for name in ('_mulai_request_keuangan_aset62','_selesai_request_keuangan_aset62'):
        s=definition(src,name)
        s=once(s,'lajur._konteks_nonstok_kandidat()','lajur._konteks_susut63(CASE WHEN p_jalur=\'posting_susut\'THEN NULL ELSE\'manusia\'END)')
        out.append(s)
    plan=definition(src,'simpan_rencana_susut_kandidat')
    plan=once(plan,'OR extract(day FROM start_day)<>1','')
    plan=once(plan,'extract(year FROM start_day+make_interval(months=>life))>9999','extract(year FROM lajur.tanggal_susut63(start_day,life))>9999')
    plan=once(plan,"OR effective>current_date OR effective<=plan.tanggal_mulai OR extract(day FROM effective)<>1 OR p_data->>'prorata'<>'batas_bulan'",
                    "OR effective<plan.tanggal_mulai OR p_data->>'prorata'<>'batas_jadwal'")
    plan=once(plan,'AND periode>=$3','AND tanggal>=$3')
    out.append(plan)
    for name in ('binding_susut_posting_kandidat','snapshot_susut_posting_kandidat','posting_susut_fixture'):
        s=definition(src,name)
        s=once(s,'lajur._konteks_nonstok_kandidat()',"lajur._konteks_susut63("+("'sistem'"if name=='posting_susut_fixture'else'NULL')+")")
        if name=='snapshot_susut_posting_kandidat':
            s=once(s,'DECLARE t uuid;a uuid;b jsonb;', 'DECLARE t uuid;a uuid;b jsonb;first_day date;')
            s=once(s,' n:=(extract(year FROM p_period)::int-extract(year FROM p.tanggal_mulai)::int)*12+extract(month FROM p_period)::int-extract(month FROM p.tanggal_mulai)::int;',
                ' first_day:=lajur.tanggal_susut63(p.tanggal_mulai,1);\n n:=(extract(year FROM p_period)::int-extract(year FROM first_day)::int)*12+extract(month FROM p_period)::int-extract(month FROM first_day)::int;')
            s=once(s,"bookday:=(p_period+interval'1 month'-interval'1 day')::date;",'bookday:=p_period+19;')
            s=once(s,'p.tanggal_mulai>current_date OR bookday>current_date',"p.tanggal_mulai>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date OR bookday>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date")
            s=once(s,'p_period>=cutoff','bookday>=cutoff')
            s=once(s,'akhir>=p_period AND awal<=bookday','akhir>=bookday AND awal<=bookday')
            s=once(s,"(periods->0->>'awal')::date>p_period","(periods->0->>'awal')::date>bookday")
            s=once(s,'Bulan harus dalam tepat satu periode terbuka; tidak backdate/geser','Tanggal20 harus dalam tepat satu periode terbuka; urutan ditahan tanpa menggeser tanggal')
            s=s.replace('Review Finance simulasi belum lengkap atau sumber berubah; jangan posting/geser tanggal','Aktivasi atau sumber aset berubah; otomatisasi ditahan tanpa menggeser tanggal')
        if name=='posting_susut_fixture':
            s=once(s,'Penyusutan buku fixture · ','Penyusutan otomatis Sistem · ')
        out.append(s)
    correction=definition(src,'snapshot_koreksi_susut_kandidat')
    correction=once(correction,'akhir>=e.periode AND awal<=e.tanggal','akhir>=e.tanggal AND awal<=e.tanggal')
    correction=once(correction,"(periods->0->>'awal')::date>e.periode","(periods->0->>'awal')::date>e.tanggal")
    out.append(correction)
    out.append((ROOT/'qa/aset_tetap/formal63/automation63.sql').read_text())
    return '\n\n'.join(out).rstrip()+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    value=render().encode();Path(a.output).write_bytes(value)
    print(hashlib.sha256(value).hexdigest(),len(value))
