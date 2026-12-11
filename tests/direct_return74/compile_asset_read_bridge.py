"""Read-only source wiring after the exact common return74 bridge.
No asset posting, stock effect or scheduler change is enabled by this fragment.
"""
from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parents[2];base=W/'backend/migrations/0074_purchase_return_bridge.sql'
parts=base.read_text().split('$payload_return74$');assert len(parts)==3
rows=json.loads(parts[1]);changes=[]
def sub(s,a,b):assert s.count(a)==1,(a[:80],s.count(a));return s.replace(a,b)
def edit(name,fn):
 row=next(x for x in rows if x['signature'].startswith('lajur.'+name+'('));c={k:v for k,v in row.items()if k not in ['old','new','old_sha256']};c.update(old=row['new'],new=fn(row['new']),old_sha256=hashlib.sha256(row['new'].encode()).hexdigest());changes.append(c)
def resolver(s):
 a="IF kind='return'AND src->>'kind'='direct_invoice'THEN RETURN lajur._sumber_retur_stok74(t,src);END IF;"
 return sub(s,a,a+"\n IF kind='return'AND src->>'kind'='asset_invoice'THEN RETURN lajur._sumber_retur_aset74(t,src);END IF;")
edit('_sumber_penyelesaian69',resolver)
def reader(s):
 s=sub(s,'DECLARE native74 lajur.pembelian_barang_stok%ROWTYPE;', 'DECLARE asset74 lajur.versi_dokumen_pembelian65%ROWTYPE;native74 lajur.pembelian_barang_stok%ROWTYPE;')
 a="""IF target='return'THEN
   SELECT z.*INTO native74"""
 b="""IF target='return'THEN
   SELECT z.*INTO asset74 FROM lajur.tagihan_pembelian65 registry
    JOIN LATERAL(SELECT *FROM lajur.versi_dokumen_pembelian65 asset_version WHERE(asset_version.perusahaan_id,asset_version.dokumen_id)=(registry.perusahaan_id,registry.id)
     ORDER BY asset_version.revisi DESC LIMIT 1)z ON true
    WHERE(registry.perusahaan_id,registry.id,registry.jenis)=(t,doc,'aset');
   SELECT z.*INTO native74"""
 s=sub(s,a,b)
 s=sub(s,"IF native74.id IS NOT NULL THEN", "IF asset74.id IS NOT NULL THEN\n   source_kind:='asset_invoice';doc:=asset74.dokumen_id;version_id:=asset74.id;revision:=asset74.revisi;\n  ELSIF native74.id IS NOT NULL THEN")
 s=sub(s,"IF src->>'source_kind'IS DISTINCT FROM'direct_invoice'THEN", "IF src->>'source_kind'IS DISTINCT FROM'direct_invoice'AND src->>'source_kind'IS DISTINCT FROM'asset_invoice'THEN")
 s=sub(s,"IF source_kind='direct_invoice'THEN number:=", "IF source_kind IN('direct_invoice','asset_invoice')THEN number:=")
 a="""used_tax74:=0;
   IF source_kind='direct_invoice'THEN"""
 b="""IF source_kind='asset_invoice'THEN
    SELECT count(*),coalesce(sum((i.snapshot->>'credit_minor')::bigint),0)INTO used_q,used_v
    FROM lajur.dokumen_penyelesaian69 h JOIN LATERAL(SELECT *FROM lajur.versi_penyelesaian69 z
     WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY z.revisi DESC LIMIT 1)z ON z.status='aktif'
    JOIN lajur.item_retur_aset74 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(z.perusahaan_id,z.dokumen_id,z.revisi)
    WHERE(h.perusahaan_id,h.sumber_id,h.sumber_versi,h.jenis)=(t,doc,version_id,target)
     AND h.id IS DISTINCT FROM exclude_doc AND i.unit_id=(r->>'order_item_id')::uuid;
   END IF;
   used_tax74:=0;
   IF source_kind='direct_invoice'THEN"""
 s=sub(s,a,b)
 s=sub(s,"IF remaining<0 OR (r->>'value_minor')::bigint-used_v<0 THEN", "IF remaining<0 OR (CASE WHEN source_kind='asset_invoice'THEN(r->>'credit_minor')::bigint ELSE(r->>'value_minor')::bigint END)-used_v<0 THEN")
 s=sub(s,"available:=available+(r->>'value_minor')::bigint-used_v+CASE", "available:=available+CASE WHEN source_kind='asset_invoice'THEN(r->>'credit_minor')::bigint ELSE(r->>'value_minor')::bigint END-used_v+CASE")
 s=sub(s,"'tax',CASE WHEN r->'tax_snapshot'IS NOT NULL", "'tax',CASE WHEN source_kind='asset_invoice'THEN r->'api_tax'WHEN r->'tax_snapshot'IS NOT NULL")
 s=sub(s,"'warehouse',CASE WHEN src->>'source_kind'='direct_invoice'THEN", "'warehouse',CASE WHEN src->>'source_kind'='asset_invoice'THEN NULL WHEN src->>'source_kind'='direct_invoice'THEN")
 s=sub(s,"'received_on',CASE WHEN src->>'source_kind'='direct_invoice'THEN", "'received_on',CASE WHEN src->>'source_kind'='asset_invoice'THEN NULL WHEN src->>'source_kind'='direct_invoice'THEN")
 s=sub(s,"'recognized_on',CASE WHEN src->>'source_kind'='direct_invoice'THEN", "'recognized_on',CASE WHEN src->>'source_kind'='asset_invoice'THEN(src->>'source_date')::date WHEN src->>'source_kind'='direct_invoice'THEN")
 return s
edit('_baca_sumber_penyelesaian69',reader)
sql=base.read_text().replace(parts[1],json.dumps(changes,ensure_ascii=False))
sql=sql[:sql.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')]
sql=sql.replace('-- Exact73 source bridge; private fragments, not a standalone installer.', '-- Asset read-source bridge after exact common74; inactive until the complete package passes.')
p=W/'backend/migrations/0074_purchase_return_asset_read.sql';p.write_text(sql);print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_ASSET_READ_NOT_POSTING',functions=len(changes),sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
