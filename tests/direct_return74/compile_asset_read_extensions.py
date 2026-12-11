"""Closed read-facade composition after asset effect hooks. No money writes or
new privileges. Asset sources remain native registry65/unit identities.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];base=W/'backend/migrations/0074_purchase_return_bridge.sql';parts=base.read_text().split('$payload_return74$');versions={r['signature']:r for r in json.loads(parts[1])}
for name in ['0074_purchase_return_asset_read.sql','0074_purchase_return_asset_preview.sql','0074_purchase_return_asset_apply.sql']:
 for r in json.loads((W/'backend/migrations'/name).read_text().split('$payload_return74$')[1]):versions[r['signature']]=r
changes=[]
def sub(s,a,b):assert s.count(a)==1,(a[:100],s.count(a));return s.replace(a,b)
def edit(name,fn):
 r=next(x for x in versions.values()if x['signature'].startswith('lajur.'+name+'('));c={k:v for k,v in r.items()if k not in['old','new','old_sha256']};c.update(old=r['new'],new=fn(r['new']),old_sha256=hashlib.sha256(r['new'].encode()).hexdigest());changes.append(c)
def facade(s):
 s=sub(s,"account_kind NOT IN('payable_account','vendor_credit_account','cash_account')", "account_kind NOT IN('payable_account','vendor_credit_account','cash_account','asset_gain_account')")
 anchor="    ELSE r.kategori='aset'AND r.saldo_normal='debit'"
 extra="""    WHEN'asset_gain_account'THEN r.kategori='pendapatan'AND r.saldo_normal='kredit'
     AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 k WHERE(k.perusahaan_id,k.kode)=(t,r.kode))
"""+anchor;s=sub(s,anchor,extra)
 anchor="AND position(lower(q)IN lower(native.nomor||' '||native.nomor_faktur||' '||coalesce(native.snapshot->'pemasok'->>'nama','')))>0)"
 addition="""AND position(lower(q)IN lower(native.nomor||' '||native.nomor_faktur||' '||coalesce(native.snapshot->'pemasok'->>'nama','')))>0
    UNION ALL SELECT registry.id,recognized.tanggal,asset_header.nomor
     FROM lajur.tagihan_pembelian65 registry JOIN lajur.dokumen_pembelian65 asset_header
      ON(asset_header.perusahaan_id,asset_header.id)=(registry.perusahaan_id,registry.aset_dokumen_id)
     JOIN LATERAL(SELECT *FROM lajur.versi_dokumen_pembelian65 asset_version
      WHERE(asset_version.perusahaan_id,asset_version.dokumen_id)=(asset_header.perusahaan_id,asset_header.id)
      ORDER BY asset_version.revisi DESC LIMIT 1)asset_version ON asset_version.status='disetujui'
     JOIN lajur.peristiwa_pembelian_aset65 recognized
      ON(recognized.perusahaan_id,recognized.dokumen_id,recognized.jenis)=(registry.perusahaan_id,registry.id,'akui')
     WHERE registry.perusahaan_id=t AND registry.jenis='aset'AND kind='return'
      AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,recognized.id))
      AND position(lower(q)IN lower(asset_header.nomor||' '||coalesce(asset_version.snapshot->'pemasok'->>'nama','')))>0)"""
 assert s.count(anchor)==2;s=s.replace(anchor,addition);return s
edit('baca_penyelesaian_pembelian69',facade)
def source_reader(s):
 a="'value_minor',r->>'value_minor',\n    'tax',CASE"
 b="""'value_minor',r->>'value_minor',
    'asset',CASE WHEN src->>'effect_kind'='asset'THEN jsonb_build_object('asset_id',r->>'asset_id',
     'ordinal',(r->>'source_ordinal')::integer,'serial',r->>'serial','location',r->>'location')END,
    'tax',CASE"""
 return sub(s,a,b)
edit('_baca_sumber_penyelesaian69',source_reader)
def summary(s):return sub(s,"'origin',CASE WHEN v.snapshot->'source'->>'source_kind'='direct_invoice'THEN'direct'ELSE'receipt'END", "'origin',CASE WHEN v.snapshot->'source'->>'effect_kind'='asset'THEN'asset'WHEN v.snapshot->'source'->>'source_kind'='direct_invoice'THEN'direct'ELSE'receipt'END")
edit('_ringkasan_penyelesaian_inti69_70',summary)
def preview(s):return sub(s,"WHEN p->>'kind'='return'THEN'Barang keluar", "WHEN p->>'kind'='return'AND s->'source'->>'effect_kind'='asset'THEN'Unit aset dilepas dan kredit pemasok dicatat sesuai sumber. Nilai buku dan penyusutan terkait berjejak; kas, DP dan utang asal tidak berubah otomatis. Kelengkapan fiskal belum diverifikasi oleh Lajur.'\n   WHEN p->>'kind'='return'THEN'Barang keluar")
edit('pratinjau_penyelesaian_pembelian69',preview)
raw=parts[0]+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+parts[2];raw=raw[:raw.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];raw=raw.replace('-- Exact73 source bridge; private fragments, not a standalone installer.', '-- Read-only asset source/picker/detail extensions; all existing ACL and authoritative writers are unchanged.')
p=W/'backend/migrations/0074_purchase_return_asset_read_extensions.sql';p.write_text(raw);print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_ASSET_READ_EXTENSIONS',functions=len(changes),sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
