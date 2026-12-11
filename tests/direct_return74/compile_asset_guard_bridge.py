"""Compose narrow dependency guards AFTER known replay and acquisition locks.
No guard is placed in general detail/binding readers. Existing attributes stay.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];capture=W/'docs/qa/direct_return74/ASSET74-GUARDS-PREDECESSOR.json'
assert hashlib.sha256(capture.read_bytes()).hexdigest()=='d12a2f6978de66aa63352dea72dafd059aae02dbc35cb682218ead7d14eb3d4e'
data=json.loads(capture.read_text());changes=[]
def sub(s,a,b):assert s.count(a)==1,(a[:100],s.count(a));return s.replace(a,b)
for r in data['functions']:
 s=r['source'];name=r['signature'].split('lajur.')[1].split('(')[0]
 if name=='simpan_rencana_susut_kandidat':
  a=' IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n SELECT * INTO STRICT asset'
  b=" IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n IF p_action='mulai'AND lajur._aset_diretur74(t,source.perolehan_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit aset sudah diretur; penyusutan baru tidak dapat diaktifkan';END IF;\n SELECT * INTO STRICT asset"
 elif name in['posting_susut_fixture','balik_susut_fixture']:
  a=' PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;'
  b=a+"\n IF lajur._aset_diretur74(t,p.perolehan_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nilai buku sudah dipakai oleh retur aset aktif; perubahan penyusutan ditahan';END IF;"
 elif name=='simpan_nonstok_kandidat':
  a=' IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n -- Lock the same source/master/account/period objects'
  b=" IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n IF p_aksi='balik'AND lajur._aset_diretur74(t,p_id)AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat return_source74 WHERE(return_source74.perusahaan_id,return_source74.perolehan_id,return_source74.id,return_source74.jenis)=(t,p_id,p_asal,'akui'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan aset mempunyai retur aktif; jurnal asal tetap utuh';END IF;\n -- Lock the same source/master/account/period objects"
 elif name=='jalankan_susut_aset62':
  a=" ELSE\n  SELECT coalesce(max(x.ordinal),0)+1 INTO n FROM lajur.pelaksanaan_susut63"
  b=" ELSE\n  IF lajur._aset_diretur74(t,p.perolehan_id)THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'alasan','Unit aset sudah diretur');END IF;\n  SELECT coalesce(max(x.ordinal),0)+1 INTO n FROM lajur.pelaksanaan_susut63"
 else:raise AssertionError(name)
 new=sub(s,a,b);attrs=r['attributes'];ignored=['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl'];semantic={k:v for k,v in attrs.items()if k not in ignored};semantic['proacl']=sorted(attrs['proacl']if attrs['proacl']is not None else['lajur_pilot_owner=X/lajur_pilot_owner','=X/lajur_pilot_owner'])
 changes.append(dict(signature=r['signature'],old=s,new=new,old_sha256=hashlib.sha256(s.encode()).hexdigest(),semantic_attributes=semantic,owner=r['owner'],language=r['language'],result=r['result']))
base=(W/'backend/migrations/0074_purchase_return_bridge.sql').read_text();parts=base.split('$payload_return74$');raw=parts[0]+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+parts[2];raw=raw[:raw.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')]
raw=raw.replace('-- Exact73 source bridge; private fragments, not a standalone installer.', '-- Asset dependency guards below the canonical acquisition mutex; known replay is preserved.')
for name,row in data['views'].items():
 old=row['definition'];anchor="WHERE h.jenis = 'return'::text AND l.perusahaan_id";assert old.count(anchor)==1
 new=old.replace(anchor,"WHERE h.jenis = 'return'::text AND l.ordinal_stok IS NOT NULL AND l.perusahaan_id")
 # Static exact predecessor, preserve the existing view owner/ACL/options/OID.
 raw+="\nDO $view_asset74$DECLARE old text;before_attrs jsonb;after_attrs jsonb;BEGIN\n SELECT pg_get_viewdef(c.oid,true),to_jsonb(c)INTO STRICT old,before_attrs FROM pg_class c WHERE c.oid='lajur."+name+"'::regclass;\n IF encode(sha256(convert_to(old,'UTF8')),'hex')<>'"+hashlib.sha256(old.encode()).hexdigest()+"'THEN RAISE EXCEPTION 'Exact physical view predecessor differs';END IF;\n EXECUTE 'CREATE OR REPLACE VIEW lajur."+name+" WITH(security_barrier=true)AS '||$new_view_asset74$"+new+"$new_view_asset74$;\n SELECT to_jsonb(c)INTO STRICT after_attrs FROM pg_class c WHERE c.oid='lajur."+name+"'::regclass;\n IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Physical view attributes changed';END IF;\nEND $view_asset74$;\n"
p=W/'backend/migrations/0074_purchase_return_asset_guards.sql';p.write_text(raw);print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_ASSET_MUTATION_GUARDS',functions=len(changes),views=len(data['views']),sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
