"""Exact73 sales reader/capacity delta, inactive until the full return bridge.

Neither invoicing nor order fulfilment is fabricated. Native billing facts keep
meaning 'invoiced'; unbilled returns consume a separate, typed source budget.
This tool emits source only. It is not an installer or a functional QA receipt.
"""
from pathlib import Path
import hashlib
import json

W = Path(__file__).resolve().parents[2]
CAPTURE = W / 'docs/qa/direct_return74/UNBILLED74-NATIVE-PREDECESSORS.json'
if hashlib.sha256(CAPTURE.read_bytes()).hexdigest() != '668099cdf1b2dde0f27e3b3417f24feef9620db51b7ba4cb92b012ff29c64ebb':
    raise ValueError('Exact native sales predecessor capture required')
extra = W / 'docs/qa/direct_return74/UNBILLED74-CAPACITY-PREDECESSORS.json'
if hashlib.sha256(extra.read_bytes()).hexdigest() != '808962481c2f95813285d059b1238973dafe1c88ee05f7836d853ab95b28b6b7':
    raise ValueError('Exact capacity/frontier predecessor capture required')
ROWS = json.loads(CAPTURE.read_text())['functions']
additional = json.loads(extra.read_text())['functions']
for row in additional:
    previous = [r for r in ROWS if r['name'] == row['name']]
    if previous and previous[0]['body_sha256'] != row['body_sha256']:
        raise ValueError('Two native captures disagree')
ROWS = [r for r in ROWS if r['name'] not in {a['name'] for a in additional}] + additional
changes = []


def sub(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Expected one predecessor anchor: {before[:100]!r}')
    return source.replace(before, after)


def edit(name, transform):
    row, = [r for r in ROWS if r['name'] == name]
    old = row['body']
    new = transform(old)
    if new == old or hashlib.sha256(old.encode()).hexdigest() != row['body_sha256']:
        raise ValueError(f'Predecessor body mismatch: {name}')
    changes.append(dict(signature=row['signature'], old=old, new=new,
                        old_sha256=row['body_sha256'],
                        semantic_attributes=row['semantic_attributes'],
                        owner=row['owner'], language=row['language'], result=row['result']))


def invoice(source):
    source = sub(source, 'source_snap jsonb;source_link jsonb;',
                 'source_snap jsonb;source_link jsonb;unbilled_return74 jsonb;')
    anchor = "bs:=lajur._tertagih_sumber48(t,src,p_kecuali,p_event_before,p_abaikan_akar);take:=(r->>'jumlah')::numeric;remaining_q:=sj.jumlah-(bs->>'jumlah')::numeric;"
    source = sub(source, anchor, """bs:=lajur._tertagih_sumber48(t,src,p_kecuali,p_event_before,p_abaikan_akar);
   -- A return is not an invoice/DP tax-coverage event. Bound it by the same
   -- immutable event ordinal for historical proof; do not exclude this invoice
   -- root from the distinct return family.
   unbilled_return74:=lajur._retur_pengiriman_belum_tagih74(t,sj.id,NULL,p_event_before);
   take:=(r->>'jumlah')::numeric;remaining_q:=sj.jumlah-(bs->>'jumlah')::numeric-(unbilled_return74->>'jumlah')::numeric;""")
    source = sub(source, "remaining_n:=coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(bs->>'neto_minor')::numeric;",
                 "remaining_n:=coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(bs->>'neto_minor')::numeric-(unbilled_return74->>'neto_minor')::numeric;")
    return sub(source, "remaining_v:=coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(bs->>'ppn_minor')::numeric;",
               "remaining_v:=coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(bs->>'ppn_minor')::numeric-(unbilled_return74->>'ppn_minor')::numeric;")


def source_reader(source):
    source = sub(source, "raw_item jsonb;used jsonb;remaining numeric;", "raw_item jsonb;used jsonb;unbilled_return74 jsonb;remaining numeric;")
    source = sub(source, "remaining:=sj.jumlah-(used->>'jumlah')::numeric;", """unbilled_return74:=lajur._retur_pengiriman_belum_tagih74(t,sj.id);
  remaining:=sj.jumlah-(used->>'jumlah')::numeric-(unbilled_return74->>'jumlah')::numeric;""")
    source = sub(source, "Pengiriman yang dipilih sudah ditagih seluruhnya", "Pengiriman tidak memiliki sisa yang dapat ditagih setelah tagihan dan retur")
    source = sub(source, "'neto_tersisa_minor',coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(used->>'neto_minor')::numeric,",
                 "'neto_tersisa_minor',coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(used->>'neto_minor')::numeric-(unbilled_return74->>'neto_minor')::numeric,")
    return sub(source, "'ppn_tersisa_minor',coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(used->>'ppn_minor')::numeric,",
               "'ppn_tersisa_minor',coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(used->>'ppn_minor')::numeric-(unbilled_return74->>'ppn_minor')::numeric,")


def order_unbilled(source):
    source = sub(source, "sum(v.nilai::numeric-(b.s->>'neto_minor')::numeric-(b.s->>'ppn_minor')::numeric)",
                 "sum(v.nilai::numeric-(b.s->>'neto_minor')::numeric-(b.s->>'ppn_minor')::numeric-(r.s->>'neto_minor')::numeric-(r.s->>'ppn_minor')::numeric)")
    return sub(source, "NULL,p_event_before)s)b\n WHERE", "NULL,p_event_before)s)b\n CROSS JOIN LATERAL(SELECT lajur._retur_pengiriman_belum_tagih74(t,v.id,NULL,p_event_before)s)r\n WHERE")


def frontier(source):
    anchor = "  OR EXISTS(SELECT FROM lajur.refund_penjualan47 r LEFT JOIN"
    return sub(source, anchor, """  OR EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.versi_pengiriman46 v
    ON(v.perusahaan_id,v.id,v.pesanan_id)=(r.perusahaan_id,r.pengiriman46_versi_id,p_order)
    WHERE(r.perusahaan_id,r.peristiwa_id)=(t,e.id))
""" + anchor)


def event_capacity(source):
    anchor = "  UNION ALL SELECT(dx.doc->>'pesanan_id')::uuid FROM lajur.refund_penjualan47"
    return sub(source, anchor, """  UNION ALL SELECT v.pesanan_id FROM lajur.retur_penjualan47 h JOIN lajur.versi_pengiriman46 v
   ON(v.perusahaan_id,v.id)=(h.perusahaan_id,h.pengiriman46_versi_id)
   WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)
""" + anchor)


def current_capacity(source):
    source = sub(source, "DECLARE q lajur.versi_pemesanan44%ROWTYPE;", "DECLARE source_version74 uuid;q lajur.versi_pemesanan44%ROWTYPE;")
    anchor = " budget:=lajur._kapasitas_pesanan_dp49(t,p_order);"
    return sub(source, anchor, """ -- Current aggregate invariant, separate from historical snapshot replay.
 -- Only source versions with a typed return footprint need the new check.
 FOR source_version74 IN SELECT v.id FROM lajur.versi_pengiriman46 v
  WHERE(v.perusahaan_id,v.pesanan_id)=(t,p_order)AND v.aksi<>'hapus'
   AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n
    WHERE(n.perusahaan_id,n.akar_id)=(t,v.akar_id)AND n.revisi>v.revisi)
   AND EXISTS(SELECT FROM lajur.retur_penjualan47 h
    WHERE(h.perusahaan_id,h.pengiriman46_versi_id)=(t,v.id))ORDER BY v.id LOOP
  PERFORM lajur._kuota_pengiriman_belum_tagih74(t,source_version74);
 END LOOP;
""" + anchor)


edit('_snapshot_tagihan48', invoice)
edit('rincian_sumber_tagihan53', source_reader)
edit('_belum_tagih_pesanan54', order_unbilled)
edit('_frontier_pesanan54', frontier)
edit('_validasi_kapasitas_peristiwa55', event_capacity)
edit('_validasi_kapasitas_pesanan55', current_capacity)
# Preserve all native attributes/ACL with the same reviewed exact-body bridge.
template = (W / 'backend/migrations/0074_purchase_return_bridge.sql').read_text()
a, _, tail = template.split('$payload_return74$')
tail = tail[:tail.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')]
header = '-- Inactive exact73 sales capacity delta. Requires typed unbilled source74.\n-- No invoice/return/stock/journal writer or privilege is introduced.\n'
a = header + a[a.index('SET LOCAL ROLE'):]
output = a + '$payload_return74$' + json.dumps(changes, ensure_ascii=False) + '$payload_return74$' + tail
path = W / 'backend/migrations/0074_sales_return_capacity.sql'
path.write_text(output)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA', functions=len(changes), sha256=hashlib.sha256(path.read_bytes()).hexdigest())))
