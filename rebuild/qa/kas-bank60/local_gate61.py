"""Strict LOCAL candidate successor proof. Not imported by production main/gates.
Frozen59 remains untouched. Contract is reviewed source evidence, never caller data.
"""
import hashlib,json
from pathlib import Path
import psycopg
from lifecycle_readiness61 import old,BASE_CATALOG,INDEX_READY,QUERY_MODULE,metadata,digest
from app import otomasi_perusahaan_gate as authority
from maintenance_core import system_bindings41,system_security41,MaintenanceStopped
CONTRACT=Path(__file__).with_name('lifecycle-contract.json')
CONTRACT_SHA='914b054557913e1af3d3dc6112904f5cf7cf7b2b1b8f675b4348f08fe1b82429'
PUBLIC=('kas_bank_bukti_ubah7(uuid,integer,jsonb)','kas_bank_manual7(uuid,integer,jsonb)','kas_bank_cocok7(uuid,integer,jsonb)','kas_bank_batal7(uuid,integer,jsonb)')

def identity(c):
 if c.info.user!='lajur_pilot_identity' or c.execute("SELECT session_user,current_user,current_setting('server_encoding'),current_setting('client_encoding'),current_setting('search_path')").fetchone()!=('lajur_pilot_identity','lajur_pilot_identity','UTF8','UTF8','pg_catalog'):return False
 if c.execute(authority.ROLES).fetchone()!=(True,):return False
 roles=c.execute("SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls,rolinherit FROM pg_roles WHERE rolname=ANY(%s)ORDER BY rolname",(['lajur_pilot_owner','lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b'],)).fetchall()
 if len(roles)!=4 or any(any(r[2:6])or(r[0]=='lajur_pilot_owner'and r[1])or(r[0]!='lajur_pilot_owner'and r[6])for r in roles):return False
 if c.execute("SELECT count(*)FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member WHERE r.rolname=ANY(%s)",([r[0]for r in roles],)).fetchone()!=(0,):return False
 if c.execute("SELECT n.nspowner=r.oid FROM pg_namespace n JOIN pg_roles r ON r.rolname='lajur_pilot_owner'WHERE n.nspname='lajur'").fetchone()!=(True,):return False
 if c.execute("SELECT count(*)=2,count(DISTINCT p.perusahaan_id)=2,bool_and(r.oid=p.role_oid)FROM lajur.prinsipal p JOIN pg_roles r ON r.rolname=p.role_name JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)JOIN lajur.pengguna u ON u.id=m.pengguna_id JOIN lajur.perusahaan t ON t.id=m.perusahaan_id WHERE p.role_name IN('lajur_pilot_a','lajur_pilot_b')").fetchone()!=(True,True,True):return False
 # Installation checks every human binding, independently of active business status.
 rows=c.execute("""SELECT p.role_oid=r.oid,r.rolsuper OR r.rolbypassrls OR r.rolcreatedb OR r.rolcreaterole,
 has_table_privilege(r.oid,'lajur.jurnal','SELECT'),has_table_privilege(r.oid,'lajur.baris_jurnal','SELECT'),
 has_table_privilege(r.oid,'lajur.jurnal','INSERT,UPDATE,DELETE,TRUNCATE')OR has_table_privilege(r.oid,'lajur.baris_jurnal','INSERT,UPDATE,DELETE,TRUNCATE')OR has_table_privilege(r.oid,'lajur.rekening','INSERT,UPDATE,DELETE,TRUNCATE')OR has_table_privilege(r.oid,'lajur.audit_posting','SELECT,INSERT,UPDATE,DELETE')OR has_table_privilege(r.oid,'lajur.audit_rekening','SELECT,INSERT,UPDATE,DELETE')OR has_schema_privilege(r.oid,'lajur','CREATE'),
 has_function_privilege(r.oid,'lajur.buat_rekening(text,text,text,text,text)','EXECUTE')AND has_function_privilege(r.oid,'lajur.ubah_rekening(text,text,text,text,text,boolean)','EXECUTE')AND has_function_privilege(r.oid,'lajur.siapkan_akun_awal()','EXECUTE')AND has_function_privilege(r.oid,'lajur.posting_draf(uuid,integer,date,uuid)','EXECUTE')
 FROM lajur.prinsipal p JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.keanggotaan k ON(k.pengguna_id,k.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)LEFT JOIN pg_roles r ON r.rolname=p.role_name WHERE u.jenis_subjek='manusia'""").fetchall()
 if not rows or any(r!=(True,False,True,True,False,True)for r in rows):return False
 if c.execute("SELECT NOT has_table_privilege(current_user,'lajur.jurnal','SELECT,INSERT,UPDATE,DELETE')").fetchone()!=(True,):return False
 # Reuse read-only existing41 System identity/security proof, no freeze/provision.
 systems=system_bindings41(c);system_security41(c)
 forbidden=['lajur_pilot_identity','lajur_automation_executor']+[r[0]for r in systems]
 for role in forbidden:
  for signature in PUBLIC:
   if c.execute('SELECT has_function_privilege(%s,%s,%s)',(role,'lajur.'+signature,'EXECUTE')).fetchone()!=(False,):return False
 return True

def ready(c):
 try:
  payload=CONTRACT.read_bytes()
  if hashlib.sha256(payload).hexdigest()!=CONTRACT_SHA or not old.pinned():return False
  v=json.loads(payload)
  c.execute('SET LOCAL search_path=pg_catalog')
  if c.execute("SELECT current_setting('server_version_num'),datcollate,datctype FROM pg_database WHERE datname=current_database()").fetchone()!=(v['postgres'],*v['locale']):return False
  if c.execute("SELECT current_setting('transaction_isolation'),current_setting('transaction_read_only')").fetchone()!=('repeatable read','on'):return False
  if c.execute("SELECT session_user,current_user,current_setting('server_encoding'),current_setting('client_encoding')").fetchone()!=('lajur_pilot_identity','lajur_pilot_identity','UTF8','UTF8'):return False
  checks=list(old.catalogue_checks())
  if len(checks)!=49 or v['checks_count']!=49:return False
  changed=0
  for q,p,e in checks:
   if hashlib.sha256(q.encode()).hexdigest()==v['override']['query_sha256']:
    if e!=v['override']['prior']:return False
    e=v['override']['after'];changed+=1
   if c.execute(q,p).fetchone()!=(e,):return False
  if changed!=1 or c.execute(BASE_CATALOG).fetchone()!=(v['core_after'],)or c.execute(INDEX_READY).fetchone()!=(True,):return False
  if c.execute(QUERY_MODULE).fetchone()!=(v['module_catalogue'],):return False
  m=metadata(c)
  if any(digest(m[k])!=e for k,e in v['full_metadata'].items()):return False
  if c.execute('SELECT lajur.registri_rekonsiliasi_bank61()').fetchone()!=(v['sql_sha256'],):return False
  return identity(c)
 except (ValueError,OSError,KeyError,psycopg.Error,MaintenanceStopped):return False
