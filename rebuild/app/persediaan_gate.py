"""Master-only inventory capabilities; disabling the UI does not drop its data."""
import os
from . import produk
VERSION='0022_gudang_profil_persediaan'


def enabled():
    return os.environ.get('LAJUR_PERSEDIAAN_ENABLED')=='1' and produk.enabled()


def configured():
    return os.environ.get('LAJUR_PERSEDIAAN_ENABLED')=='1'


def installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.profil_persediaan') IS NOT NULL OR to_regclass('lajur.gudang') IS NOT NULL
      OR to_regclass('lajur.audit_gudang') IS NOT NULL OR to_regclass('lajur.audit_profil_persediaan') IS NOT NULL
      OR to_regprocedure('lajur.simpan_gudang(uuid,integer,text,text,text,text,boolean)') IS NOT NULL
      OR to_regprocedure('lajur.simpan_profil_persediaan(uuid,integer,text,text,boolean)') IS NOT NULL
      OR to_regprocedure('lajur.jaga_jenis_persediaan()') IS NOT NULL
      OR EXISTS(SELECT FROM pg_trigger WHERE tgrelid=to_regclass('lajur.produk') AND tgname='jenis_persediaan_tetap' AND NOT tgisinternal)""").fetchone()==(True,)


def ready(conn):
    from . import pembelian_gate
    if pembelian_gate.installed(conn):return pembelian_gate.ready(conn)
    return conn.execute("""WITH roles AS(SELECT * FROM pg_roles WHERE rolname IN('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')),
 tabs AS(SELECT * FROM pg_class WHERE oid IN(to_regclass('lajur.gudang'),to_regclass('lajur.profil_persediaan'),to_regclass('lajur.audit_gudang'),to_regclass('lajur.audit_profil_persediaan'))),
 expected(sig,hash,definer) AS(VALUES ('lajur.simpan_gudang(uuid,integer,text,text,text,text,boolean)','a1409448b4835ae92f5e8ddc101c63d3',true),('lajur.simpan_profil_persediaan(uuid,integer,text,text,boolean)','70b76c84ee15fe4a776dbc1a4a5a38ee',true),('lajur.jaga_jenis_persediaan()','ea07621ca59a27e5b49c5962b0c8212b',false)),
 funcs AS(SELECT p.*,e.definer,e.hash FROM expected e JOIN pg_proc p ON p.oid=to_regprocedure(e.sig))
 SELECT
 (SELECT count(*)=4 AND bool_and(relkind='r' AND relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity) FROM tabs)
 AND EXISTS(SELECT FROM pg_roles WHERE rolname='lajur_pilot_owner' AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls)
 AND(SELECT count(*)=3 AND bool_and(rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolreplication AND NOT rolinherit
 AND NOT has_schema_privilege(r.oid,'lajur','CREATE') AND NOT EXISTS(SELECT FROM pg_auth_members m WHERE m.member=r.oid)) FROM roles r)
 AND(SELECT count(*)=12 AND bool_and(has_table_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
 AND has_any_column_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
 AND NOT has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
 AND NOT has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')) FROM roles r CROSS JOIN tabs t)
 AND NOT EXISTS(SELECT FROM tabs t CROSS JOIN LATERAL aclexplode(coalesce(t.relacl,acldefault('r',t.relowner)))a WHERE a.grantee<>t.relowner
 AND(a.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'SELECT' OR a.is_grantable))
 AND(SELECT count(*)=3 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef=definer
 AND proconfig=CASE WHEN proname='jaga_jenis_persediaan' AND to_regprocedure('lajur.jaga_pemetaan_stok()') IS NOT NULL THEN ARRAY['search_path=pg_catalog','lajur.saldo_awal_reader_required=1'] ELSE ARRAY['search_path=pg_catalog'] END AND md5(prosrc)=hash) FROM funcs)
 AND(SELECT count(*)=9 AND bool_and(has_function_privilege(r.oid,f.oid,'EXECUTE')=(f.definer AND r.rolname<>'lajur_pilot_identity')
 AND NOT has_function_privilege(r.oid,f.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN funcs f)
 AND NOT EXISTS(SELECT FROM funcs f CROSS JOIN LATERAL aclexplode(coalesce(f.proacl,acldefault('f',f.proowner)))a WHERE a.grantee<>f.proowner
 AND(NOT f.definer OR a.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
 AND(SELECT count(*)=4 FROM pg_policy p WHERE p.polrelid IN(SELECT oid FROM tabs))
 AND(SELECT count(*)=4 FROM tabs t JOIN pg_policy p ON p.polrelid=t.oid WHERE p.polname='batas_perusahaan' AND p.polpermissive AND p.polcmd='*' AND p.polroles=ARRAY[0::oid]
 AND regexp_replace(pg_get_expr(p.polqual,p.polrelid),'[[:space:]]','','g')='(perusahaan_id=(SELECTkonteks.perusahaan_idFROMlajur.konteks()konteks(pengguna_id,perusahaan_id)))'
 AND pg_get_expr(p.polwithcheck,p.polrelid)=pg_get_expr(p.polqual,p.polrelid))
 AND(SELECT count(*)=8 AND bool_and(convalidated AND NOT condeferrable AND confdeltype='a' AND confupdtype='a') FROM pg_constraint WHERE conrelid IN(SELECT oid FROM tabs) AND contype='f')
 AND(SELECT count(*)=8 FROM (VALUES
 ('gudang',ARRAY['perusahaan_id'],'perusahaan',ARRAY['id']),
 ('profil_persediaan',ARRAY['perusahaan_id','produk_id'],'produk',ARRAY['perusahaan_id','id']),
 ('profil_persediaan',ARRAY['perusahaan_id','akun_persediaan'],'rekening',ARRAY['perusahaan_id','kode']),
 ('profil_persediaan',ARRAY['perusahaan_id','akun_hpp'],'rekening',ARRAY['perusahaan_id','kode']),
 ('audit_gudang',ARRAY['perusahaan_id','id'],'gudang',ARRAY['perusahaan_id','id']),
 ('audit_gudang',ARRAY['pengguna_id'],'pengguna',ARRAY['id']),
 ('audit_profil_persediaan',ARRAY['perusahaan_id','produk_id'],'profil_persediaan',ARRAY['perusahaan_id','produk_id']),
 ('audit_profil_persediaan',ARRAY['pengguna_id'],'pengguna',ARRAY['id'])
 )e(tab,cols,ref,refcols) JOIN pg_constraint c ON c.conrelid=to_regclass('lajur.'||e.tab) AND c.confrelid=to_regclass('lajur.'||e.ref)
 AND c.contype='f' AND c.convalidated AND c.conenforced AND NOT c.condeferrable AND c.confmatchtype='s' AND c.confdeltype='a' AND c.confupdtype='a'
 AND ARRAY(SELECT a.attname::text FROM unnest(c.conkey) WITH ORDINALITY k(num,pos) JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.num ORDER BY k.pos)=e.cols
 AND ARRAY(SELECT a.attname::text FROM unnest(c.confkey) WITH ORDINALITY k(num,pos) JOIN pg_attribute a ON a.attrelid=c.confrelid AND a.attnum=k.num ORDER BY k.pos)=e.refcols)
 AND(SELECT count(*)=4 FROM(VALUES('gudang',ARRAY['perusahaan_id','id']),('profil_persediaan',ARRAY['perusahaan_id','produk_id']),
 ('audit_gudang',ARRAY['perusahaan_id','id','revisi']),('audit_profil_persediaan',ARRAY['perusahaan_id','produk_id','revisi']))e(tab,cols)
 JOIN pg_constraint c ON c.conrelid=to_regclass('lajur.'||e.tab) AND c.contype='p' AND c.convalidated AND c.conenforced AND NOT c.condeferrable
 AND ARRAY(SELECT a.attname::text FROM unnest(c.conkey) WITH ORDINALITY k(num,pos) JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.num ORDER BY k.pos)=e.cols)
 AND(SELECT count(*)=2 FROM pg_trigger t WHERE t.tgrelid IN(to_regclass('lajur.audit_gudang'),to_regclass('lajur.audit_profil_persediaan')) AND NOT t.tgisinternal
 AND t.tgname='audit_tetap' AND t.tgtype=58 AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.larang_ubah_buku()'))
 AND(SELECT count(*)=CASE WHEN to_regprocedure('lajur.jaga_pemetaan_stok()') IS NULL THEN 2 ELSE 3 END FROM pg_trigger t WHERE t.tgrelid IN(SELECT oid FROM tabs) AND NOT t.tgisinternal)
 AND(to_regprocedure('lajur.jaga_pemetaan_stok()') IS NULL OR EXISTS(SELECT FROM pg_trigger t WHERE t.tgrelid=to_regclass('lajur.profil_persediaan') AND t.tgname='pemetaan_stok_tetap' AND NOT t.tgisinternal AND t.tgtype=19 AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.jaga_pemetaan_stok()') AND t.tgattr::text='4 5'))
 AND(SELECT count(*)=1 FROM pg_trigger t WHERE t.tgrelid=to_regclass('lajur.produk') AND t.tgname='jenis_persediaan_tetap' AND NOT t.tgisinternal
 AND t.tgtype=19 AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.jaga_jenis_persediaan()')
 AND t.tgattr::text=(SELECT attnum::text FROM pg_attribute WHERE attrelid=t.tgrelid AND attname='jenis'))
 AND NOT EXISTS(WITH expected(tab,name,pos,typ,nn,ident,gen,def) AS(VALUES ('audit_gudang','id',2,'uuid',true,'','',NULL),('audit_gudang','pengguna_id',4,'uuid',true,'','',NULL),('audit_gudang','perusahaan_id',1,'uuid',true,'','',NULL),('audit_gudang','revisi',3,'integer',true,'','',NULL),('audit_gudang','snapshot',6,'jsonb',true,'','',NULL),('audit_gudang','waktu',5,'timestamp with time zone',true,'','','transaction_timestamp()'),('audit_profil_persediaan','pengguna_id',4,'uuid',true,'','',NULL),('audit_profil_persediaan','perusahaan_id',1,'uuid',true,'','',NULL),('audit_profil_persediaan','produk_id',2,'uuid',true,'','',NULL),('audit_profil_persediaan','revisi',3,'integer',true,'','',NULL),('audit_profil_persediaan','snapshot',6,'jsonb',true,'','',NULL),('audit_profil_persediaan','waktu',5,'timestamp with time zone',true,'','','transaction_timestamp()'),('gudang','aktif',8,'boolean',true,'','',NULL),('gudang','catatan',7,'text',true,'','',NULL),('gudang','id',2,'uuid',true,'','',NULL),('gudang','kode',4,'text',true,'','',NULL),('gudang','lokasi_fisik',6,'text',true,'','',NULL),('gudang','nama',5,'text',true,'','',NULL),('gudang','perusahaan_id',1,'uuid',true,'','',NULL),('gudang','revisi',3,'integer',true,'','',NULL),('profil_persediaan','aktif',6,'boolean',true,'','',NULL),('profil_persediaan','akun_hpp',5,'text',true,'','',NULL),('profil_persediaan','akun_persediaan',4,'text',true,'','',NULL),('profil_persediaan','perusahaan_id',1,'uuid',true,'','',NULL),('profil_persediaan','produk_id',2,'uuid',true,'','',NULL),('profil_persediaan','revisi',3,'integer',true,'','',NULL)), observed AS(
 SELECT t.relname::text,a.attname::text,a.attnum::integer,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attidentity::text,a.attgenerated::text,pg_get_expr(d.adbin,d.adrelid)
 FROM tabs t JOIN pg_attribute a ON a.attrelid=t.oid LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum) WHERE a.attnum>0 AND NOT a.attisdropped)
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 AND NOT EXISTS(WITH expected(tab,name,typ,defer,initial,valid,enforced,def) AS(VALUES ('audit_gudang','audit_gudang_id_not_null','n',false,false,true,true,'NOT NULL id'),('audit_gudang','audit_gudang_pengguna_id_fkey','f',false,false,true,true,'FOREIGN KEY (pengguna_id) REFERENCES lajur.pengguna(id)'),('audit_gudang','audit_gudang_pengguna_id_not_null','n',false,false,true,true,'NOT NULL pengguna_id'),('audit_gudang','audit_gudang_perusahaan_id_id_fkey','f',false,false,true,true,'FOREIGN KEY (perusahaan_id, id) REFERENCES lajur.gudang(perusahaan_id, id)'),('audit_gudang','audit_gudang_perusahaan_id_not_null','n',false,false,true,true,'NOT NULL perusahaan_id'),('audit_gudang','audit_gudang_pkey','p',false,false,true,true,'PRIMARY KEY (perusahaan_id, id, revisi)'),('audit_gudang','audit_gudang_revisi_check','c',false,false,true,true,'CHECK (revisi > 0)'),('audit_gudang','audit_gudang_revisi_not_null','n',false,false,true,true,'NOT NULL revisi'),('audit_gudang','audit_gudang_snapshot_check','c',false,false,true,true,'CHECK (jsonb_typeof(snapshot) = ''object''::text)'),('audit_gudang','audit_gudang_snapshot_not_null','n',false,false,true,true,'NOT NULL snapshot'),('audit_gudang','audit_gudang_waktu_not_null','n',false,false,true,true,'NOT NULL waktu'),('audit_profil_persediaan','audit_profil_persediaan_pengguna_id_fkey','f',false,false,true,true,'FOREIGN KEY (pengguna_id) REFERENCES lajur.pengguna(id)'),('audit_profil_persediaan','audit_profil_persediaan_pengguna_id_not_null','n',false,false,true,true,'NOT NULL pengguna_id'),('audit_profil_persediaan','audit_profil_persediaan_perusahaan_id_not_null','n',false,false,true,true,'NOT NULL perusahaan_id'),('audit_profil_persediaan','audit_profil_persediaan_perusahaan_id_produk_id_fkey','f',false,false,true,true,'FOREIGN KEY (perusahaan_id, produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id, produk_id)'),('audit_profil_persediaan','audit_profil_persediaan_pkey','p',false,false,true,true,'PRIMARY KEY (perusahaan_id, produk_id, revisi)'),('audit_profil_persediaan','audit_profil_persediaan_produk_id_not_null','n',false,false,true,true,'NOT NULL produk_id'),('audit_profil_persediaan','audit_profil_persediaan_revisi_check','c',false,false,true,true,'CHECK (revisi > 0)'),('audit_profil_persediaan','audit_profil_persediaan_revisi_not_null','n',false,false,true,true,'NOT NULL revisi'),('audit_profil_persediaan','audit_profil_persediaan_snapshot_check','c',false,false,true,true,'CHECK (jsonb_typeof(snapshot) = ''object''::text)'),('audit_profil_persediaan','audit_profil_persediaan_snapshot_not_null','n',false,false,true,true,'NOT NULL snapshot'),('audit_profil_persediaan','audit_profil_persediaan_waktu_not_null','n',false,false,true,true,'NOT NULL waktu'),('gudang','gudang_aktif_not_null','n',false,false,true,true,'NOT NULL aktif'),('gudang','gudang_catatan_check','c',false,false,true,true,'CHECK (catatan = btrim(catatan) AND length(catatan) <= 500 AND catatan !~ ''[[:cntrl:]]''::text)'),('gudang','gudang_catatan_not_null','n',false,false,true,true,'NOT NULL catatan'),('gudang','gudang_id_not_null','n',false,false,true,true,'NOT NULL id'),('gudang','gudang_kode_check','c',false,false,true,true,'CHECK (kode ~ ''^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$''::text)'),('gudang','gudang_kode_not_null','n',false,false,true,true,'NOT NULL kode'),('gudang','gudang_lokasi_fisik_check','c',false,false,true,true,'CHECK (lokasi_fisik = btrim(lokasi_fisik) AND length(lokasi_fisik) >= 1 AND length(lokasi_fisik) <= 240 AND lokasi_fisik !~ ''[[:cntrl:]]''::text)'),('gudang','gudang_lokasi_fisik_not_null','n',false,false,true,true,'NOT NULL lokasi_fisik'),('gudang','gudang_nama_check','c',false,false,true,true,'CHECK (nama = btrim(nama) AND length(nama) >= 1 AND length(nama) <= 120 AND nama !~ ''[[:cntrl:]]''::text)'),('gudang','gudang_nama_not_null','n',false,false,true,true,'NOT NULL nama'),('gudang','gudang_perusahaan_id_fkey','f',false,false,true,true,'FOREIGN KEY (perusahaan_id) REFERENCES lajur.perusahaan(id)'),('gudang','gudang_perusahaan_id_not_null','n',false,false,true,true,'NOT NULL perusahaan_id'),('gudang','gudang_pkey','p',false,false,true,true,'PRIMARY KEY (perusahaan_id, id)'),('gudang','gudang_revisi_check','c',false,false,true,true,'CHECK (revisi > 0)'),('gudang','gudang_revisi_not_null','n',false,false,true,true,'NOT NULL revisi'),('profil_persediaan','profil_persediaan_aktif_not_null','n',false,false,true,true,'NOT NULL aktif'),('profil_persediaan','profil_persediaan_akun_hpp_not_null','n',false,false,true,true,'NOT NULL akun_hpp'),('profil_persediaan','profil_persediaan_akun_persediaan_not_null','n',false,false,true,true,'NOT NULL akun_persediaan'),('profil_persediaan','profil_persediaan_perusahaan_id_akun_hpp_fkey','f',false,false,true,true,'FOREIGN KEY (perusahaan_id, akun_hpp) REFERENCES lajur.rekening(perusahaan_id, kode)'),('profil_persediaan','profil_persediaan_perusahaan_id_akun_persediaan_fkey','f',false,false,true,true,'FOREIGN KEY (perusahaan_id, akun_persediaan) REFERENCES lajur.rekening(perusahaan_id, kode)'),('profil_persediaan','profil_persediaan_perusahaan_id_not_null','n',false,false,true,true,'NOT NULL perusahaan_id'),('profil_persediaan','profil_persediaan_perusahaan_id_produk_id_fkey','f',false,false,true,true,'FOREIGN KEY (perusahaan_id, produk_id) REFERENCES lajur.produk(perusahaan_id, id)'),('profil_persediaan','profil_persediaan_pkey','p',false,false,true,true,'PRIMARY KEY (perusahaan_id, produk_id)'),('profil_persediaan','profil_persediaan_produk_id_not_null','n',false,false,true,true,'NOT NULL produk_id'),('profil_persediaan','profil_persediaan_revisi_check','c',false,false,true,true,'CHECK (revisi > 0)'),('profil_persediaan','profil_persediaan_revisi_not_null','n',false,false,true,true,'NOT NULL revisi')),observed AS(
 SELECT t.relname::text,c.conname::text,c.contype::text,c.condeferrable,c.condeferred,c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true)
 FROM tabs t JOIN pg_constraint c ON c.conrelid=t.oid)
 SELECT FROM((TABLE expected EXCEPT TABLE observed) UNION ALL(TABLE observed EXCEPT TABLE expected))x)
 AND(SELECT count(*)=32 AND bool_and(t.tgenabled IN('O','A')) FROM pg_trigger t WHERE t.tgisinternal
 AND t.tgconstraint IN(SELECT oid FROM pg_constraint WHERE conrelid IN(SELECT oid FROM tabs) AND contype='f'))
 AND NOT EXISTS(SELECT FROM pg_constraint c JOIN pg_index i ON i.indexrelid=c.conindid WHERE c.conrelid IN(SELECT oid FROM tabs) AND c.contype='p' AND(NOT i.indisvalid OR NOT i.indisready OR NOT i.indisunique))
 AND EXISTS(SELECT FROM pg_index WHERE indexrelid=to_regclass('lajur.gudang_kode_perusahaan') AND indisunique AND indisvalid
 AND pg_get_indexdef(indexrelid)='CREATE UNIQUE INDEX gudang_kode_perusahaan ON lajur.gudang USING btree (perusahaan_id, lower(kode))')""").fetchone()==(True,)
