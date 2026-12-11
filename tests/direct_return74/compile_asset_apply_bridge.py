"""Canonical writer69 effect dispatch; not a standalone installer.
Requires asset source/read/preview plus private asset hooks before this bridge.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];base=W/'backend/migrations/0074_purchase_return_bridge.sql';parts=base.read_text().split('$payload_return74$');rows=json.loads(parts[1]);versions={r['signature']:r for r in rows}
for name in ['0074_purchase_return_asset_read.sql','0074_purchase_return_asset_preview.sql']:
 for r in json.loads((W/'backend/migrations'/name).read_text().split('$payload_return74$')[1]):versions[r['signature']]=r
changes=[]
def sub(s,a,b):assert s.count(a)==1,(a[:100],s.count(a));return s.replace(a,b)
def edit(name,fn):
 r=next(x for x in versions.values()if x['signature'].startswith('lajur.'+name+'('));c={k:v for k,v in r.items()if k not in['old','new','old_sha256']};c.update(old=r['new'],new=fn(r['new']),old_sha256=hashlib.sha256(r['new'].encode()).hexdigest());changes.append(c)
def resolver(s):
 a=" SELECT jsonb_agg(i.snapshot||jsonb_build_object('quantity',trim_scale(i.jumlah)::text,'base_quantity',trim_scale(i.jumlah_dasar)::text,"
 start=s.index(a);end=s.index(" RETURN parent||",start)
 old=s[start:end]
 new=""" IF parent->>'effect_kind'='asset'THEN
  SELECT jsonb_agg(i.snapshot ORDER BY i.urutan)INTO items FROM lajur.item_retur_aset74 i
   WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,d.id,e.revisi);
 ELSE
"""+old+" END IF;\n"
 return s[:start]+new+s[end:]
edit('_sumber_penyelesaian69',resolver)
def locking(s):
 s=sub(s,"src:=lajur._sumber_penyelesaian69(t,p);po:=(src->>'order_id')::uuid;", "src:=lajur._sumber_penyelesaian69(t,p);po:=CASE WHEN src->>'effect_kind'='asset'THEN(src->>'invoice_registry_id')::uuid ELSE(src->>'order_id')::uuid END;")
 assert s.count("IF p->>'kind'='return'THEN")==2;s=s.replace("IF p->>'kind'='return'THEN", "IF p->>'kind'='return'AND src->>'effect_kind'IS DISTINCT FROM'asset'THEN")
 anchor=" PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(src->'supplier'->>'id')::uuid)FOR UPDATE;"
 extra=""" IF p->>'kind'='return'AND src->>'effect_kind'='asset'THEN
  PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
  FOR d IN SELECT DISTINCT(x->>'acquisition_id')::uuid FROM jsonb_array_elements(src->'items')x ORDER BY 1 LOOP
   PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||d::text,0));
   PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,d)FOR UPDATE;
   IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
  END LOOP;
  FOR d IN SELECT DISTINCT(x->>'asset_id')::uuid FROM jsonb_array_elements(src->'items')x ORDER BY 1 LOOP
   PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,d)FOR SHARE;
   PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,d)FOR SHARE;
   PERFORM 1 FROM lajur.profil_susut_posting_kandidat WHERE perusahaan_id=t FOR SHARE;
  END LOOP;
 END IF;
"""
 s=sub(s,anchor,extra+anchor)
 anchor="  UNION SELECT x->>'input_vat_account'FROM jsonb_array_elements(src->'items')x WHERE p->>'kind'='return'"
 addition=anchor+"""
  UNION SELECT p->'input'->>'gain_account'WHERE p->>'kind'='return'AND src->>'effect_kind'='asset'
  UNION SELECT x->>'asset_account'FROM jsonb_array_elements(src->'items')x WHERE p->>'kind'='return'AND src->>'effect_kind'='asset'
  UNION SELECT e.snapshot->'binding'->'profil'->>'akun_akumulasi'FROM lajur.entry_susut_kandidat e
   WHERE e.perusahaan_id=t AND p->>'kind'='return'AND src->>'effect_kind'='asset'
    AND e.aset_id IN(SELECT(x->>'asset_id')::uuid FROM jsonb_array_elements(src->'items')x)"""
 return sub(s,anchor,addition)
edit('_kunci_penyelesaian69',locking)
def writer(s):
 hold=""" IF p->'source'->>'kind'='asset_invoice'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting retur aset masih menunggu integrasi penghentian, register dan bukti atomik; tidak ada perubahan disimpan';END IF;
""";s=sub(s,hold,'')
 s=sub(s," PERFORM lajur.kunci_request_stok26(t,keys);", " keys:=keys||lajur._request_retur_aset74(t,p);\n IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Request anak penghentian bertabrakan';END IF;\n PERFORM lajur.kunci_request_stok26(t,keys);")
 s=sub(s," input:=s->'input';src:=s->'source';deleted:=p->>'action'='delete';", " input:=s->'input';src:=s->'source';deleted:=p->>'action'='delete';\n PERFORM lajur._stop_retur_aset74(t,p,s);")
 a="  INSERT INTO lajur.item_penyelesaian69 VALUES(";start=s.index(a);end=s.index(" END LOOP;",start);old=s[start:end]
 s=s[:start]+"""  IF src->>'effect_kind'='asset'AND p->>'kind'='return'THEN
   INSERT INTO lajur.item_retur_aset74(perusahaan_id,dokumen_id,revisi,unit_id,urutan,tagihan_id,versi_dokumen,revisi_dokumen,pengakuan_id,snapshot)
    VALUES(t,doc,(p->>'revision')::integer+1,(row->>'asset_unit_id')::uuid,idx,(src->>'invoice_registry_id')::uuid,
     (src->>'source_version')::uuid,(src->>'source_revision')::integer,(src->>'recognition_event_id')::uuid,row);
  ELSE
"""+old+"  END IF;\n"+s[end:]
 assert s.count("IF p->>'kind'='return'THEN")==3;s=s.replace("IF p->>'kind'='return'THEN", "IF p->>'kind'='return'AND src->>'effect_kind'IS DISTINCT FROM'asset'THEN")
 return s
edit('simpan_penyelesaian_pembelian69',writer)
def proof(s):
 s=sub(s,"TG_TABLE_NAME IN('item_penyelesaian69','asal_baris_retur74')", "TG_TABLE_NAME IN('item_penyelesaian69','asal_baris_retur74','item_retur_aset74')")
 a=" SELECT coalesce(jsonb_agg(i.snapshot ORDER BY i.urutan),'[]')INTO items FROM lajur.item_penyelesaian69 i\n  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi);"
 b=""" IF v.payload->'source'->>'kind'='asset_invoice'THEN
  SELECT coalesce(jsonb_agg(i.snapshot ORDER BY i.urutan),'[]')INTO items FROM lajur.item_retur_aset74 i
   WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi);
 ELSE
"""+a+"\n END IF;";s=sub(s,a,b)
 a=" IF h.sumber_tagihan65 IS NOT NULL THEN\n  IF h.jenis<>"
 b=" IF v.payload->'source'->>'kind'='asset_invoice'THEN\n  PERFORM lajur._bukti_retur_aset74(t,h.id,v.revisi);\n ELSIF h.sumber_tagihan65 IS NOT NULL THEN\n  IF h.jenis<>";s=sub(s,a,b)
 a="IF h.jenis<>'refund'AND coalesce((SELECT sum(CASE WHEN h.sumber_tagihan65 IS NOT NULL THEN (i.snapshot->>'credit_minor')::bigint ELSE i.nilai_minor END)FROM lajur.item_penyelesaian69 i\n  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi)),0)<>v.total_minor THEN"
 b="""IF h.jenis<>'refund'AND (CASE WHEN v.payload->'source'->>'kind'='asset_invoice'THEN
  coalesce((SELECT sum((i.snapshot->>'credit_minor')::bigint)FROM lajur.item_retur_aset74 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi)),0)
 ELSE coalesce((SELECT sum(CASE WHEN h.sumber_tagihan65 IS NOT NULL THEN (i.snapshot->>'credit_minor')::bigint ELSE i.nilai_minor END)FROM lajur.item_penyelesaian69 i
  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi)),0)END)<>v.total_minor THEN""";s=sub(s,a,b)
 s=sub(s,"OR(h.jenis='return')IS DISTINCT FROM(l.ordinal_stok IS NOT NULL)", "OR(h.jenis='return'AND v.snapshot->'source'->>'effect_kind'IS DISTINCT FROM'asset')IS DISTINCT FROM(l.ordinal_stok IS NOT NULL)")
 return s
edit('jaga_bukti_penyelesaian69',proof)
raw=parts[0]+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+parts[2];raw=raw[:raw.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')]
raw=raw.replace('-- Exact73 source bridge; private fragments, not a standalone installer.', '-- Asset effect dispatch in canonical69. Requires the complete disposal/worker/read projection and final package gates.')
raw+="\nCREATE CONSTRAINT TRIGGER bukti_retur_aset74 AFTER INSERT ON lajur.item_retur_aset74 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_penyelesaian69();\n"
p=W/'backend/migrations/0074_purchase_return_asset_apply.sql';p.write_text(raw);print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_ASSET_APPLY_NOT_RELEASED',functions=len(changes),sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
