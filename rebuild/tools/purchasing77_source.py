"""Closed source77 composition from exact approved76 plus reviewed G1 SQL.
No DB connection or apply on import. Source composition is not release proof.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
MODULE="0077_supplier_default_accounts"
BASE76="7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a"
BASE_SQL="96771f535dd15dfb163b2308cbaf236f29cded2a715a3264a6679f8a3e23e85e"
BASE_REF="df9217cf857ab3ae3970e74f3f1e49259154861b71641a9ce9783ed926bb001a"
BASE_QUERY="1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3"
REFERENCE_SHA="540d2e94ec943bd6447179bb32773fb8a771fc19a4a52f2c2159265d98ef1f9e"
CONVENTION="closed-source-descriptor-sha256-v1"
SQL_PINS={"backend/migrations/pending_purchase_default_guards77.sql":"73c16a24b353acc969ae3e87ac174b8fe60c4cb036e91f4d31a85d4135b9c142","backend/migrations/pending_purchase_defaults_reader77.sql":"9722b69f16b5624df42edd3c4b788aa2198222a57b40c53625cf00219eb86306","rebuild/migrations/0077_supplier_default_accounts.sql":"15e4c3df54089230ee17693defda0594174eb7a869be39771281361dbfc9e46f"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def literal(s):return "'"+s.replace("'","''")+"'"
def once(s,a,b):
 if s.count(a)!=1:raise ValueError("Ambiguous predecessor source")
 return s.replace(a,b,1)
def inputs():
 for path,pin in SQL_PINS.items():
  if sha((ROOT/path).read_bytes())!=pin:raise ValueError("Reviewed G1 source changed: "+path)
 return "\n".join((ROOT/path).read_text()for path in SQL_PINS)
def controlled_query():
 raw=(ROOT/"rebuild/app/next110_registry.sql").read_bytes()
 refraw=(ROOT/"rebuild/app/next110_startup_reference.json").read_bytes()
 if sha(raw)!=BASE_QUERY or sha(refraw)!=BASE_REF:raise ValueError("Unsealed source76 catalogue")
 ref=json.loads(refraw);old=ref["controlled_names"]
 if len(old)!=120 or len(set(old))!=120:raise ValueError("Wrong predecessor control set")
 additions=["function:lajur._baca_uang_muka_inti76_77(text,jsonb)","function:lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)","function:lajur._validasi_akun_pembelian77(uuid,text,text)","function:lajur._validasi_dp_pembelian77(uuid,text)","function:lajur.akun_pembelian_default77()","function:lajur.baca_uang_muka_pembelian70(text,jsonb)","function:lajur.kunci_akun_pembelian_default77(integer)","function:lajur.proyeksi_default_pembelian77()","function:lajur.simpan_akun_pembelian_default77(uuid,integer,text,text,text)","function:lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)","function:lajur.simpan_uang_muka_pembelian70(jsonb)","function:lajur.verifikasi_default_pembelian77(jsonb,text,text,boolean)","relation:lajur.profil_akun_pembelian77"]
 names=sorted(set(old+additions))
 arr=lambda values:"ARRAY["+",".join(literal(x)for x in values)+"]::text[]"
 text=raw.decode()
 if text.count(arr(old))!=2:raise ValueError("Unexpected exact catalogue shape")
 text=text.replace(arr(old),arr(names))
 pos=text.index("SELECT CASE WHEN(SELECT v FROM fingerprint)")
 return text[:pos]+"SELECT v FROM fingerprint\n",names
@dataclass(frozen=True)
class Plan:
 module:str
 registry_sha256:str
 source_sql:str
 rendered_sha256:str
 descriptor:dict
 bridge_sql:str
 registry75_body_md5:str
 source_rows:list
 target_rows:list
 catalogue_query:str
 controlled_names:list
 promotable:bool=False
 native_verified:bool=False
def compose():
 import next110_ap_bundle as previous
 old=previous.plan()
 if(old.module,old.registry_sha256,old.rendered_sha256)!=("0076_laporan_periode_aset",BASE76,BASE_SQL):raise ValueError("Exact approved source76 required")
 if old.promotable or old.native_verified:raise ValueError("Source must not infer native proof")
 rows=previous.rows()+[[old.module,BASE76]]
 if len(rows)!=73 or len({v for v,h in rows})!=73 or any(not re.fullmatch("[0-9a-f]{64}",h)for v,h in rows):raise ValueError("Closed73 marker map required")
 rawref=(ROOT/"rebuild/contracts/purchasing237_catalogue.json").read_bytes()
 if sha(rawref)!=REFERENCE_SHA:raise ValueError("Independent G1 catalogue proof changed")
 proof=json.loads(rawref)
 if proof["sql_pins"]!=SQL_PINS or proof["baseline_registry"]!=BASE76 or proof["baseline_rendered"]!=BASE_SQL:raise ValueError("Source proof does not match reviewed input")
 payload=inputs();catalogue,names=controlled_query()
 values=",".join("("+literal(v)+","+literal(h)+")"for v,h in rows)
 registry_template="""
CREATE OR REPLACE FUNCTION lajur.registri_ppn_pasangan75()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $purchase77_registry$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=74
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES """+values+","+ "("+literal(MODULE)+",'@PURCHASE77_DESCRIPTOR@')"+"""),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul)
 SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL(TABLE observed EXCEPT TABLE expected))x)
$purchase77_registry$;
"""
 # Existing public74 signature, owner and ACL are retained. Only its exact
 # reviewed registry75 body expectation changes; tax catalogue check remains.
 key="CREATE OR REPLACE FUNCTION lajur.registri_inti_keuangan74()"
 if old.bridge_sql.count(key)!=1:raise ValueError("Missing closed74 bridge")
 bridge=key+old.bridge_sql.split(key,1)[1]
 descriptor=dict(convention=CONVENTION,module=MODULE,predecessor_module=old.module,
  predecessor_registry_sha256=BASE76,predecessor_rendered_sha256=BASE_SQL,
  source_inputs=SQL_PINS,source_rows=rows,independent_source_reference_sha256=REFERENCE_SHA,registry75_template_sha256=sha(registry_template.encode()),
  bridge74_source_sha256=sha(bridge.encode()),catalogue_query_sha256=sha(catalogue.encode()),
  builder_sha256=sha(Path(__file__).read_bytes()))
 contract=sha(json.dumps(descriptor,sort_keys=True,separators=(",",":")).encode())
 registry=once(registry_template,"@PURCHASE77_DESCRIPTOR@",contract)
 body=registry.split("$purchase77_registry$",2)[1];body_md5=hashlib.md5(body.encode()).hexdigest()
 bridge=once(bridge,"md5(p.prosrc)='"+old.registry75_body_md5+"'","md5(p.prosrc)='"+body_md5+"'")
 sql="SET LOCAL ROLE lajur_pilot_owner;\n"+payload+"\n"+registry+"\n"+bridge+"\nINSERT INTO lajur.migrasi_modul VALUES("+literal(MODULE)+","+literal(contract)+");\n"
 return Plan(MODULE,contract,sql,sha(sql.encode()),descriptor,registry+"\n"+bridge,body_md5,rows,rows+[[MODULE,contract]],catalogue,names)
def verify(plan):
 if plan!=compose()or plan.promotable or plan.native_verified:raise ValueError("Unreviewed source or native-proof claim")
 return True
