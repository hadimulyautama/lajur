"""Additional transfer metadata. Existing inventory/ledger gates remain mandatory."""
import os
from . import saldo_awal_gate,persediaan_gate
VERSION='0025_transfer_sebagian'


def configured():return os.environ.get('LAJUR_TRANSFER_STOK_ENABLED')=='1'


def writable():return configured() and persediaan_gate.enabled() and os.environ.get('LAJUR_POSTING_ENABLED')=='1'


def installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.transfer_stok') IS NOT NULL OR to_regclass('lajur.nomor_transfer_stok') IS NOT NULL
      OR to_regprocedure('lajur.snapshot_transfer(uuid,uuid,uuid,uuid,uuid,date,text)') IS NOT NULL
      OR to_regprocedure('lajur.simpan_transfer(uuid,uuid,uuid,text,uuid,uuid,uuid,date,text)') IS NOT NULL
      OR to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])') IS NOT NULL
      OR to_regprocedure('lajur.saldo_pasangan_transfer(uuid,uuid,uuid,uuid)') IS NOT NULL
      OR to_regprocedure('lajur.jaga_transfer_stok()') IS NOT NULL
      OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN('cek_kunci_transfer','saldo_pasangan_transfer','snapshot_transfer','simpan_transfer','jaga_transfer_stok'))
      OR EXISTS(SELECT FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])') AND strpos(prosrc,'lajur.cek_kunci_transfer')>0)""").fetchone()==(True,)


def ready(conn):
    from . import pembelian_gate
    if pembelian_gate.installed(conn):return pembelian_gate.ready(conn)
    return conn.execute("""WITH rels AS(SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur' AND c.relname IN('nomor_transfer_stok','transfer_stok','peristiwa_stok','koreksi_transfer_stok')),
 funcs AS(SELECT p.* FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'
 AND p.proname IN('_catat_transfer25','_ids_koreksi_transfer25','_kunci_data_transfer25','_kunci_request_transfer25','_payload_koreksi_transfer25','_payload_transfer25','_saldo_transfer25','_simpan_transfer25','_snapshot_koreksi_transfer25','_snapshot_transfer25','_validasi_jumlah_transfer25','cek_kunci_transfer','jaga_koreksi_transfer','jaga_transfer_stok','saldo_pasangan_transfer','simpan_koreksi_transfer','simpan_transfer','simpan_transfer_sebagian','snapshot_koreksi_transfer','snapshot_transfer','snapshot_transfer_sebagian')),
 fks AS(SELECT c.* FROM pg_constraint c WHERE c.conrelid IN(SELECT oid FROM rels) AND c.contype='f'),
 metadata AS(SELECT jsonb_build_object(
 'relations',(SELECT jsonb_agg(jsonb_build_object('name',r.relname,'kind',r.relkind,'owner',pg_get_userbyid(r.relowner),
  'rls',r.relrowsecurity,'force',r.relforcerowsecurity,'options',r.reloptions,'view',CASE WHEN r.relkind='v' THEN pg_get_viewdef(r.oid) ELSE NULL END,
  'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)
   FROM aclexplode(coalesce(r.relacl,acldefault('r',r.relowner)))a)) ORDER BY r.relname) FROM rels r),
 'columns',(SELECT jsonb_agg(jsonb_build_array(r.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attisdropped,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),
  CASE WHEN a.attcollation=0 THEN NULL ELSE(SELECT n.nspname||'.'||c.collname FROM pg_collation c JOIN pg_namespace n ON n.oid=c.collnamespace WHERE c.oid=a.attcollation) END,
  (SELECT jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END,x.privilege_type,x.is_grantable) ORDER BY x.grantee,x.privilege_type) FROM aclexplode(a.attacl)x)) ORDER BY r.relname,a.attnum)
  FROM rels r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(r.relname,c.conname,c.contype,c.condeferrable,c.condeferred,c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true)) ORDER BY r.relname,c.conname) FROM rels r JOIN pg_constraint c ON c.conrelid=r.oid),
 'indexes',(SELECT jsonb_agg(jsonb_build_array(r.relname,i.indisunique,i.indisprimary,i.indisvalid,i.indisready,pg_get_indexdef(i.indexrelid)) ORDER BY r.relname,pg_get_indexdef(i.indexrelid)) FROM rels r JOIN pg_index i ON i.indrelid=r.oid),
 'policies',(SELECT jsonb_agg(jsonb_build_array(r.relname,p.polname,p.polcmd,p.polpermissive,
  (SELECT jsonb_agg(CASE WHEN x=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x) END ORDER BY x) FROM unnest(p.polroles)x),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid)) ORDER BY r.relname,p.polname) FROM rels r JOIN pg_policy p ON p.polrelid=r.oid),
 'triggers',(SELECT jsonb_agg(v ORDER BY v::text) FROM(SELECT jsonb_build_object('table',n.nspname||'.'||r.relname,'name',CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END,
  'function',(SELECT ns.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')' FROM pg_proc p JOIN pg_namespace ns ON ns.oid=p.pronamespace WHERE p.oid=t.tgfoid),
  'type',t.tgtype,'enabled',t.tgenabled,'internal',t.tgisinternal,'deferrable',t.tgdeferrable,'deferred',t.tginitdeferred,'attrs',t.tgattr::text,'args',encode(t.tgargs,'hex'),
  'constraint',c.conname,'definition',CASE WHEN t.tgisinternal THEN NULL ELSE pg_get_triggerdef(t.oid,true) END) v
  FROM pg_trigger t JOIN pg_class r ON r.oid=t.tgrelid JOIN pg_namespace n ON n.oid=r.relnamespace LEFT JOIN pg_constraint c ON c.oid=t.tgconstraint
  WHERE t.tgrelid IN(SELECT oid FROM rels) OR t.tgconstraint IN(SELECT oid FROM fks))x),
 'functions',(SELECT jsonb_agg(jsonb_build_object('name',p.proname,'args',oidvectortypes(p.proargtypes),'arguments',pg_get_function_arguments(p.oid),'cost',p.procost,'rows',p.prorows,'return',format_type(p.prorettype,NULL),
  'owner',pg_get_userbyid(p.proowner),'language',(SELECT lanname FROM pg_language WHERE oid=p.prolang),'definer',p.prosecdef,'volatility',p.provolatile,'strict',p.proisstrict,'parallel',p.proparallel,'leakproof',p.proleakproof,'returns_set',p.proretset,
  'config',p.proconfig,'body',md5(p.prosrc),'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)
   FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a)) ORDER BY p.proname,oidvectortypes(p.proargtypes)) FROM funcs p)) AS body)
SELECT encode(sha256(convert_to(body::text,'UTF8')),'hex')=CASE WHEN (SELECT to_regclass('lajur.koreksi_transfer_stok') IS NOT NULL OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN('_catat_transfer25','_ids_koreksi_transfer25','_kunci_data_transfer25','_kunci_request_transfer25','_payload_koreksi_transfer25','_payload_transfer25','_saldo_transfer25','_simpan_transfer25','_snapshot_koreksi_transfer25','_snapshot_transfer25','_validasi_jumlah_transfer25','jaga_koreksi_transfer','simpan_koreksi_transfer','simpan_transfer_sebagian','snapshot_koreksi_transfer','snapshot_transfer_sebagian'))) THEN 'd2bd497c44396507f70279bcae841872304e0e9d59fc26dfbefffdb88dc55e1c' ELSE '618632e2b292f9e90f2d1ca00e2a793ddf88cda69a91222a38bc43229362d83d' END FROM metadata
""").fetchone()==(True,)


def partial_installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.koreksi_transfer_stok') IS NOT NULL OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN('_catat_transfer25','_ids_koreksi_transfer25','_kunci_data_transfer25','_kunci_request_transfer25','_payload_koreksi_transfer25','_payload_transfer25','_saldo_transfer25','_simpan_transfer25','_snapshot_koreksi_transfer25','_snapshot_transfer25','_validasi_jumlah_transfer25','jaga_koreksi_transfer','simpan_koreksi_transfer','simpan_transfer_sebagian','snapshot_koreksi_transfer','snapshot_transfer_sebagian'))""").fetchone()==(True,)
