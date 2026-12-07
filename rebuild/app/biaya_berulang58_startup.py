"""Frozen recurring-expense58 successor. No import-time DB or activation."""
import hashlib
from . import biaya_lunas57_startup as prior
VERSION='0058_biaya_berulang'
MIGRATION_SHA='f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'
EXPECTED='6491ca10114c8219d285350aec6d779a93db123bced902cddca8663f38543cd6'
SYSTEM_AFTER='cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2'
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': '707ee8043eddadb8134e86c90af2797cb0e05a05795de6aae58b802ad417a71f', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '3d81b627e1917290b2654dac671ef4c058a5b25ed2e6449550494550c14c8513', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': 'cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2'}
RELATIONS=('nomor_biaya_berulang58', 'jadwal_biaya_berulang58', 'pelaksanaan_biaya_berulang58', 'asal_biaya_berulang58', 'kesehatan_biaya_berulang58')
FUNCTIONS=('_awal_biaya_berulang58', '_cek_template_biaya58', '_hasil_biaya_berulang58', '_isian_biaya_berulang58', '_item_terposting_biaya58', '_konteks_biaya_berulang58', '_kunci_nonce_biaya58', '_kunci_request_transfer25', '_parent_biaya_berulang58', '_snapshot_biaya_berulang58', 'biaya_berulang_jatuh_tempo58', 'catat_kesehatan_biaya_berulang58', 'identitas_biaya_berulang58', 'jaga_asal_biaya_berulang58', 'jaga_jadwal_biaya_berulang58', 'jaga_pelaksanaan_biaya_berulang58', 'jalankan_biaya_berulang58', 'kunci_request_biaya', 'normalisasi_biaya_berulang58', 'posting_draf', 'registri_biaya_berulang58', 'simpan_biaya_berulang58', 'status_biaya_berulang58', 'tanggal_biaya_berulang58', 'validasi_request_stok26')
CATALOG="WITH rels AS(SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur' AND c.relname IN('nomor_biaya_berulang58','jadwal_biaya_berulang58','pelaksanaan_biaya_berulang58','asal_biaya_berulang58','kesehatan_biaya_berulang58')),\n funcs AS(SELECT p.* FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN('_awal_biaya_berulang58','_cek_template_biaya58','_hasil_biaya_berulang58','_isian_biaya_berulang58','_item_terposting_biaya58','_konteks_biaya_berulang58','_kunci_nonce_biaya58','_kunci_request_transfer25','_parent_biaya_berulang58','_snapshot_biaya_berulang58','biaya_berulang_jatuh_tempo58','catat_kesehatan_biaya_berulang58','identitas_biaya_berulang58','jaga_asal_biaya_berulang58','jaga_jadwal_biaya_berulang58','jaga_pelaksanaan_biaya_berulang58','jalankan_biaya_berulang58','kunci_request_biaya','normalisasi_biaya_berulang58','posting_draf','registri_biaya_berulang58','simpan_biaya_berulang58','status_biaya_berulang58','tanggal_biaya_berulang58','validasi_request_stok26')),\n fks AS(SELECT c.* FROM pg_constraint c WHERE c.conrelid IN(SELECT oid FROM rels) AND c.contype='f'),\n metadata AS(SELECT jsonb_build_object(\n 'relations',(SELECT jsonb_agg(jsonb_build_object('name',r.relname,'kind',r.relkind,'owner',pg_get_userbyid(r.relowner),\n  'rls',r.relrowsecurity,'force',r.relforcerowsecurity,'options',r.reloptions,'view',CASE WHEN r.relkind='v' THEN pg_get_viewdef(r.oid) ELSE NULL END,\n  'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)\n   FROM aclexplode(coalesce(r.relacl,acldefault('r',r.relowner)))a)) ORDER BY r.relname) FROM rels r),\n 'columns',(SELECT jsonb_agg(jsonb_build_array(r.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attisdropped,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),\n  CASE WHEN a.attcollation=0 THEN NULL ELSE(SELECT n.nspname||'.'||c.collname FROM pg_collation c JOIN pg_namespace n ON n.oid=c.collnamespace WHERE c.oid=a.attcollation) END,\n  (SELECT jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END,x.privilege_type,x.is_grantable) ORDER BY x.grantee,x.privilege_type) FROM aclexplode(a.attacl)x)) ORDER BY r.relname,a.attnum)\n  FROM rels r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)),\n 'constraints',(SELECT jsonb_agg(jsonb_build_array(r.relname,c.conname,c.contype,c.condeferrable,c.condeferred,c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true)) ORDER BY r.relname,c.conname) FROM rels r JOIN pg_constraint c ON c.conrelid=r.oid),\n 'indexes',(SELECT jsonb_agg(jsonb_build_array(r.relname,i.indisunique,i.indisprimary,i.indisvalid,i.indisready,pg_get_indexdef(i.indexrelid)) ORDER BY r.relname,pg_get_indexdef(i.indexrelid)) FROM rels r JOIN pg_index i ON i.indrelid=r.oid),\n 'policies',(SELECT jsonb_agg(jsonb_build_array(r.relname,p.polname,p.polcmd,p.polpermissive,\n  (SELECT jsonb_agg(CASE WHEN x=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x) END ORDER BY x) FROM unnest(p.polroles)x),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid)) ORDER BY r.relname,p.polname) FROM rels r JOIN pg_policy p ON p.polrelid=r.oid),\n 'triggers',(SELECT jsonb_agg(v ORDER BY v::text) FROM(SELECT jsonb_build_object('table',n.nspname||'.'||r.relname,'name',CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END,\n  'function',(SELECT ns.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')' FROM pg_proc p JOIN pg_namespace ns ON ns.oid=p.pronamespace WHERE p.oid=t.tgfoid),\n  'type',t.tgtype,'enabled',t.tgenabled,'internal',t.tgisinternal,'deferrable',t.tgdeferrable,'deferred',t.tginitdeferred,'attrs',t.tgattr::text,'args',encode(t.tgargs,'hex'),\n  'constraint',c.conname,'definition',CASE WHEN t.tgisinternal THEN NULL ELSE pg_get_triggerdef(t.oid,true) END) v\n  FROM pg_trigger t JOIN pg_class r ON r.oid=t.tgrelid JOIN pg_namespace n ON n.oid=r.relnamespace LEFT JOIN pg_constraint c ON c.oid=t.tgconstraint\n  WHERE t.tgrelid IN(SELECT oid FROM rels) OR t.tgconstraint IN(SELECT oid FROM fks))x),\n 'functions',(SELECT jsonb_agg(jsonb_build_object('name',p.proname,'args',oidvectortypes(p.proargtypes),'arguments',pg_get_function_arguments(p.oid),'cost',p.procost,'rows',p.prorows,'return',format_type(p.prorettype,NULL),\n  'owner',pg_get_userbyid(p.proowner),'language',(SELECT lanname FROM pg_language WHERE oid=p.prolang),'definer',p.prosecdef,'volatility',p.provolatile,'strict',p.proisstrict,'parallel',p.proparallel,'leakproof',p.proleakproof,'returns_set',p.proretset,\n  'config',p.proconfig,'body',md5(p.prosrc),'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)\n   FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a)) ORDER BY p.proname,oidvectortypes(p.proargtypes)) FROM funcs p)) AS body)\nSELECT encode(sha256(convert_to(body::text,'UTF8')),'hex') FROM metadata"
# Native17-epoch evidence: startup69/20c0309bf5d4/result, source9a59bbab...
# A whole four-function tuple belongs to ONE physical epoch; never combine
# independently accepted historical bodies or choose an epoch from body hashes.
SHARED_SIGNATURES=(
 'lajur.kunci_request_biaya(uuid,uuid[])',
 'lajur.posting_draf(uuid,integer,date,uuid)',
 'lajur.validasi_request_stok26(uuid,uuid[])',
 'lajur._kunci_request_transfer25(uuid,uuid[])',
)
SHARED_NAMES=tuple(x.split('(')[0].split('.')[1]for x in SHARED_SIGNATURES)
PREDECESSOR_HASHES={42: ('4e605702698b001a2bc0913388e27dc727cc5e197d658c52851eb3d39f585b07', '39a93aa62f76cf62e3c5544731dc11685494c3f5abea284c3018e021304dbea6', '55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e', 'a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e'), 45: ('bbdec3cb378e8c2cbd95b45a6a0060043c2a04d4844fa3883e4fcf135928ae28', '07f60225e6ff63c6fbc2a5563f3c5e63453514015894f885c8ce10f16bedea42', '55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e', 'a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e'), 46: ('daa8a19582338b649417149a75ea256786be630261c839293c49ff5b53f582e9', '74a0d85efb87754d51241fcdd9fcfc4e9ec0c818a57b1e6c76d1a9408ce2f7dd', '55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e', 'a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e'), 53: ('fb29d45fcf5e09f4eb748f1f458598e4c163bc2fd14bc5629673e4d27eb99fe8', '36f02b8a98d21a638b01951f0674921ed8c7c74df722aa22d995ebfffb679e7e', '55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e', 'a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e')}
STAGE_RELATIONS={
 45:('nomor_dp_pemesanan45','dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45'),
 46:('nomor_pengiriman46','pengiriman46','versi_pengiriman46','reservasi_pengiriman46'),
 53:(),
}
STAGE_FUNCTIONS={45: ('lajur._isian_dp_pemesanan45(jsonb)', 'lajur._tanpa_pajak_dp45(jsonb)', 'lajur._saldo_dp_pemesanan45(uuid,uuid,uuid)', 'lajur._jaga_pesanan_dp45(uuid,uuid,jsonb,text)', 'lajur._snapshot_dp_pemesanan45(uuid,uuid,integer,uuid,integer,text,jsonb,uuid)', 'lajur.pratinjau_dp_pemesanan45(uuid,integer,uuid,integer,text,jsonb)', 'lajur._kunci_dp_pemesanan45(uuid,uuid,text)', 'lajur.simpan_dp_pemesanan45(uuid,integer,uuid,integer,uuid,text,jsonb,text)', 'lajur.jaga_dp_pemesanan45()', 'lajur.registri_dp_pemesanan45()'), 46: ('lajur._isian_pengiriman46(jsonb)', 'lajur._pemenuhan_pengiriman46(uuid,uuid,uuid,uuid,bigint)', 'lajur._jaga_pesanan_pengiriman46(uuid,uuid,jsonb,text)', 'lajur._kunci_pengiriman46(uuid,uuid,text)', 'lajur._snapshot_pengiriman46(uuid,uuid,integer,uuid,integer,text,jsonb,uuid,bigint,bigint)', 'lajur.pratinjau_pengiriman46(uuid,integer,uuid,integer,text,jsonb)', 'lajur.simpan_pengiriman46(uuid,integer,uuid,integer,uuid,text,jsonb,text)', 'lajur.jaga_pengiriman46()', 'lajur.registri_pengiriman46()'), 53: ('lajur.posisi_tagihan47(uuid,integer,date)', 'lajur._status_tagihan53(uuid)', 'lajur.daftar_tagihan47(integer,integer,text,text)', 'lajur.rincian_sumber_tagihan53(uuid[],uuid)', 'lajur.posisi_aksi_penjualan53(text,uuid,integer)', 'lajur.posisi_dana_penjualan53(uuid,uuid)', 'lajur._daftar_dana_pesanan53(uuid,uuid,uuid,integer,integer)', 'lajur.daftar_dana_pesanan53(uuid,integer,integer)', 'lajur.daftar_dana_tagihan53(uuid,integer,integer)', 'lajur.sumber_retur_tagihan53(uuid)')}
EXCLUSIVE_FUNCTIONS=tuple(x for x in FUNCTIONS if x not in SHARED_NAMES)


def _quoted(values):
 return ','.join("'"+x+"'"for x in values)


def _function_names(signatures):
 return tuple(x.split('(')[0].split('.')[1]for x in signatures)


def _any_objects(relations,names):
 relation=("EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace"
  " WHERE n.nspname='lajur' AND c.relname IN("+_quoted(relations)+"))")if relations else'false'
 function=("EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace"
  " WHERE n.nspname='lajur' AND p.proname IN("+_quoted(names)+"))")if names else'false'
 return '('+relation+' OR '+function+')'


def _complete_stage(epoch):
 relations=STAGE_RELATIONS[epoch];signatures=STAGE_FUNCTIONS[epoch]
 # Both exact signatures and total name count are needed: a missing signature
 # or an unexpected overload must not masquerade as a complete physical epoch.
 checks=["(SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace"
  " WHERE n.nspname='lajur' AND p.proname IN("+_quoted(_function_names(signatures))+"))="+str(len(signatures))]
 checks+=["to_regprocedure('"+x+"')IS NOT NULL"for x in signatures]
 if relations:
  checks+=["(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace"
   " WHERE n.nspname='lajur' AND c.relkind='r' AND c.relname IN("+_quoted(relations)+"))="+str(len(relations))]
 return '('+' AND '.join(checks)+')'


_STAGE_CTES=','.join('physical'+str(epoch)+' AS(SELECT '
 +_any_objects(STAGE_RELATIONS[epoch],_function_names(STAGE_FUNCTIONS[epoch]))+' AS present,'
 +_complete_stage(epoch)+' AS complete)'for epoch in(45,46,53))
_EPOCH_CTE=(_STAGE_CTES+",chosen AS(SELECT CASE"
 " WHEN h.present THEN CASE WHEN h.complete AND s.complete AND d.complete THEN 53 END"
 " WHEN s.present THEN CASE WHEN s.complete AND d.complete THEN 46 END"
 " WHEN d.present THEN CASE WHEN d.complete THEN 45 END"
 " ELSE 42 END AS epoch FROM physical45 d CROSS JOIN physical46 s CROSS JOIN physical53 h)")
PREDECESSOR_SQL='WITH '+_EPOCH_CTE+' SELECT epoch FROM chosen'
SHARED_HASHES_SQL="SELECT ARRAY["+','.join(
 "(SELECT encode(sha256(convert_to(p.prosrc,'UTF8')),'hex') FROM pg_proc p"
 " WHERE p.oid=to_regprocedure('"+x+"'))"for x in SHARED_SIGNATURES)+"]::text[]"
_EXPECTED_CTE="expected(epoch,hashes)AS(VALUES"+','.join(
 '('+str(epoch)+',ARRAY['+_quoted(hashes)+']::text[])'for epoch,hashes in PREDECESSOR_HASHES.items())+')'
_SHARED_COUNT="(SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN("+_quoted(SHARED_NAMES)+"))=4"
OWN_FOOTPRINT=_any_objects(RELATIONS,EXCLUSIVE_FUNCTIONS)
FOOTPRINT=('WITH '+_EPOCH_CTE+','+_EXPECTED_CTE+',observed AS('+SHARED_HASHES_SQL+' AS hashes)'
 ' SELECT '+OWN_FOOTPRINT+' OR NOT EXISTS(SELECT FROM chosen c JOIN expected e ON e.epoch=c.epoch'
 ' CROSS JOIN observed o WHERE o.hashes=e.hashes AND '+_SHARED_COUNT+')')
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0058_biaya_berulang')"

REGISTRY='SELECT lajur.registri_biaya_berulang58()'

def _digest(v):return type(v)is str and len(v)==64 and set(v)<=set('0123456789abcdef')and v!='0'*64

def pinned():
 return prior.pinned()and all(_digest(v)for v in (MIGRATION_SHA,EXPECTED,SYSTEM_AFTER))and all(_digest(k)and _digest(v)for k,v in PRIOR_AFTER.items())and set(PREDECESSOR_HASHES)=={42,45,46,53}and all(len(row)==4 and all(_digest(v)for v in row)for row in PREDECESSOR_HASHES.values())

def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)

def catalogue_checks():
 for q,p,e in prior.catalogue_checks():yield q,p,PRIOR_AFTER.get(hashlib.sha256(q.encode()).hexdigest(),e)
 yield CATALOG,None,EXPECTED
 yield REGISTRY,None,MIGRATION_SHA

def ready(conn):
 return pinned()and installed(conn)and all(conn.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

async def async_ready(conn):
 if not pinned():return False
 r=await conn.execute(FOOTPRINT)
 if await r.fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  r=await conn.execute(q,p)
  if await r.fetchone()!=(e,):return False
 return True

def expected_system_catalogue(conn):
 present=conn.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not pinned():raise ValueError('Kapabilitas Biaya Berulang belum terverifikasi.')
 if conn.execute("SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s",(VERSION,)).fetchone()!=(MIGRATION_SHA,):raise ValueError('Registry Biaya Berulang tidak sesuai.')
 for q,p,e in catalogue_checks():
  if conn.execute(q,p).fetchone()!=(e,):raise ValueError('Metadata atau hak Biaya Berulang tidak sesuai.')
 return SYSTEM_AFTER
