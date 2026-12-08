"""Render the narrow asset dependency successor; immutable62/63 stay untouched."""
from pathlib import Path
import hashlib,re
ROOT=Path(__file__).resolve().parents[1]
VERSION="0064_dependensi_pengakuan_aset"
PINS={62:"0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0",63:"ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6"}
def source(n):
 paths=list((ROOT/"migrations").glob(f"{n:04d}_*.sql"));assert len(paths)==1
 raw=paths[0].read_bytes();assert hashlib.sha256(raw).hexdigest()==PINS[n]
 return raw.decode()
def definition(src,name):
 rows=list(re.finditer(r"(?m)^CREATE (?:OR REPLACE )?FUNCTION lajur\."+re.escape(name)+r"\(.*?\$\$;",src,re.S));assert len(rows)==1,name
 return re.sub(r"^CREATE (?:OR REPLACE )?FUNCTION","CREATE OR REPLACE FUNCTION",rows[0][0])
def once(src,old,new):
 assert src.count(old)==1,old
 return src.replace(old,new)
def body(fn):return fn.split("AS $$",1)[1].rsplit("$$;",1)[0]
def registry():
 rows=[]
 for n in range(4,64):
  ps=list((ROOT/"migrations").glob(f"{n:04d}_*.sql"));assert len(ps)==1
  rows.append("('%s','%s')"%(ps[0].stem,hashlib.sha256(ps[0].read_bytes()).hexdigest()))
 return """CREATE FUNCTION lajur.registri_dependensi_aset64()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0064_dependensi_pengakuan_aset'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=61
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES %s),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0064_dependensi_pengakuan_aset')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_dependensi_aset64()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_dependensi_aset64()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
"""%(",".join(rows))
def replacements():
 a,b=source(62),source(63)
 snapshot=definition(a,"snapshot_nonstok_kandidat")
 snapshot=once(snapshot,"  IF src.jenis='akui'AND((balance->>'pemakaian_aktif')::int>0 OR asset.tanggal_mulai IS NOT NULL)THEN",
 """  -- A persisted plan remains a dependency before the first entry, after stop,
  -- and after a zero occurrence. Register.tanggal_mulai is deliberately NULL.
  IF src.jenis='akui'AND EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat p WHERE(p.perusahaan_id,p.aset_id)=(t,asset.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan menjadi dasar rencana penyusutan. Pembalik pengakuan belum tersedia untuk rencana yang sudah diaktifkan; penghentian tidak membatalkan rencana';END IF;
  IF src.jenis='akui'AND(balance->>'pemakaian_aktif')::int>0 THEN""")
 snapshot=once(snapshot,"  IF asset.tanggal_tiba IS NULL OR asset.tanggal_mulai IS NOT NULL OR(balance->>'akui_aktif')::int<>0 THEN",
 """  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat p WHERE(p.perusahaan_id,p.aset_id)=(t,asset.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset sudah memiliki rencana penyusutan. Pengakuan pengganti memerlukan penyelesaian koreksi rencana berjejak';END IF;
  IF asset.tanggal_tiba IS NULL OR(balance->>'akui_aktif')::int<>0 THEN""")
 contract=definition(b,"_kontrak_aset62")
 contract=once(contract,"lajur.registri_otomasi_aset63()","lajur.registri_dependensi_aset64()")
 contract=once(contract,"Kontrak otomasi aset dan penomoran kanonis belum siap","Kontrak dependensi aset dan penomoran kanonis belum siap")
 return [snapshot,contract]
def render():
 originals=[definition(source(62),"snapshot_nonstok_kandidat"),definition(source(63),"_kontrak_aset62")]
 signatures=["snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)","_kontrak_aset62()"]
 checks=[]
 for sig,fn in zip(signatures,originals):
  digest=hashlib.sha256(body(fn).encode()).hexdigest()
  checks.append("(SELECT encode(sha256(convert_to(p.prosrc,'UTF8')),'hex') FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.%s'))IS DISTINCT FROM '%s'"%(sig,digest))
 pre="""-- Guard-only successor64. No history, schedule, amount, ACL of existing functions or policy rewrite.
-- Apply only through the reviewed maintenance/backup operator.
SET LOCAL ROLE postgres;
DO $preflight64$
BEGIN
 IF lajur.registri_otomasi_aset63()IS DISTINCT FROM 'ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'
 OR to_regprocedure('lajur.registri_dependensi_aset64()')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE '0064%%')
 OR %s
 THEN RAISE EXCEPTION 'Exact63 source and absent64 required; reconcile without retry';END IF;
END $preflight64$;
SET LOCAL ROLE lajur_pilot_owner;
"""%("\n OR ".join(checks))
 return pre+"\n\n".join(replacements())+"\n\n"+registry()
if __name__=="__main__":
 import argparse
 p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args()
 data=render().encode();Path(a.output).write_bytes(data);print(hashlib.sha256(data).hexdigest(),len(data))
