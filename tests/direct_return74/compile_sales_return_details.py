"""Native47 detail/proof projection for a typed source; inactive source only.

Legacy payloads and snapshots are unchanged. New SQL columns have explicit
zero/NULL defaults in the expected record, because jsonb_populate_record does
not apply table defaults. No independent event/money/stock writer is added.
"""
from pathlib import Path
import hashlib
import json

W = Path(__file__).resolve().parents[2]
path = W / 'docs/qa/direct_return74/UNBILLED74-NATIVE-PREDECESSORS.json'
assert hashlib.sha256(path.read_bytes()).hexdigest() == '668099cdf1b2dde0f27e3b3417f24feef9620db51b7ba4cb92b012ff29c64ebb'
rows = json.loads(path.read_text())['functions']
changes = []


def sub(s, a, b):
    assert s.count(a) == 1, (a[:100], s.count(a))
    return s.replace(a, b)


def edit(name, fn):
    r, = [r for r in rows if r['name'] == name]
    assert hashlib.sha256(r['body'].encode()).hexdigest() == r['body_sha256']
    new = fn(r['body'])
    assert new.count("left(raw->>'alasan',240)")==1
    new = new.replace("left(raw->>'alasan',240)","lajur._referensi_retur74(raw->>'alasan')")
    assert new != r['body']
    changes.append(dict(signature=r['signature'], old=r['body'], new=new,
                        old_sha256=r['body_sha256'], semantic_attributes=r['semantic_attributes'],
                        owner=r['owner'], language=r['language'], result=r['result']))


def detail(s):
    s = sub(s, "neto_minor,ppn_minor,total_minor,hpp_minor,kurang_piutang_minor,kredit_pelanggan_minor,referensi)",
            "neto_minor,ppn_minor,total_minor,hpp_minor,kurang_piutang_minor,kredit_pelanggan_minor,referensi,\n  pengiriman46_versi_id,akun_belum_tagih,kurang_belum_tagih_minor)")
    s = sub(s, "(snap->>'kurang_piutang_minor')::bigint,(snap->>'kredit_pelanggan_minor')::bigint,left(raw->>'alasan',240));",
            """(snap->>'kurang_piutang_minor')::bigint,(snap->>'kredit_pelanggan_minor')::bigint,left(raw->>'alasan',240),
  CASE WHEN snap->>'source_kind'='unbilled_delivery'THEN(snap->>'pengiriman46_versi_id')::uuid END,
  CASE WHEN snap->>'source_kind'='unbilled_delivery'THEN snap->>'akun_belum_tagih'END,
  CASE WHEN snap->>'source_kind'='unbilled_delivery'THEN(snap->>'kurang_belum_tagih_minor')::bigint ELSE 0 END);""")
    s = sub(s, "akun_pendapatan,akun_persediaan,akun_hpp,akun_ppn,pajak_id,versi_pajak_id,snapshot)",
            "akun_pendapatan,akun_persediaan,akun_hpp,akun_ppn,pajak_id,versi_pajak_id,snapshot,pengiriman46_versi_id,kurang_belum_tagih_minor)")
    return sub(s, "(r->'pajak'->>'versi_id')::uuid,r);", """(r->'pajak'->>'versi_id')::uuid,r,
   CASE WHEN snap->>'source_kind'='unbilled_delivery'THEN(r->>'pengiriman46_versi_id')::uuid END,
   CASE WHEN snap->>'source_kind'='unbilled_delivery'THEN(r->>'kurang_belum_tagih_minor')::bigint ELSE 0 END);""")


def proof(s):
    s = sub(s, "'kredit_pelanggan_minor',s->'kredit_pelanggan_minor','referensi',left(raw->>'alasan',240))));",
            """'kredit_pelanggan_minor',s->'kredit_pelanggan_minor','referensi',left(raw->>'alasan',240),
  'pengiriman46_versi_id',CASE WHEN s->>'source_kind'='unbilled_delivery'THEN s->>'pengiriman46_versi_id'END,
  'akun_belum_tagih',CASE WHEN s->>'source_kind'='unbilled_delivery'THEN s->>'akun_belum_tagih'END,
  'kurang_belum_tagih_minor',CASE WHEN s->>'source_kind'='unbilled_delivery'THEN(s->>'kurang_belum_tagih_minor')::bigint ELSE 0 END)));
 -- The discriminator is server-produced and must bind the actual source
 -- version; the canonical event proof validates the entire computed snapshot.
 IF s->>'source_kind'='unbilled_delivery'AND(s->>'pengiriman46_versi_id'IS NULL OR s->>'akun_belum_tagih'IS NULL
   OR s->>'kurang_belum_tagih_minor'IS NULL)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot sumber retur pengiriman belum lengkap';END IF;""")
    return sub(s, "'pajak_id',r->'pajak'->>'pajak_id','versi_pajak_id',r->'pajak'->>'versi_id','snapshot',r)));",
               """'pajak_id',r->'pajak'->>'pajak_id','versi_pajak_id',r->'pajak'->>'versi_id','snapshot',r,
   'pengiriman46_versi_id',CASE WHEN s->>'source_kind'='unbilled_delivery'THEN r->>'pengiriman46_versi_id'END,
   'kurang_belum_tagih_minor',CASE WHEN s->>'source_kind'='unbilled_delivery'THEN(r->>'kurang_belum_tagih_minor')::bigint ELSE 0 END)));""")


edit('_tulis_detail_retur50', detail)
edit('_validasi_detail_retur52', proof)
template = (W / 'backend/migrations/0074_purchase_return_bridge.sql').read_text()
a, _, b = template.split('$payload_return74$')
b = b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')]
a = '-- Inactive native sales return detail/proof extension; no new privileges.\n' + a[a.index('SET LOCAL ROLE'):]
out = W / 'backend/migrations/0074_sales_return_details.sql'
out.write_text(a + '$payload_return74$' + json.dumps(changes, ensure_ascii=False) + '$payload_return74$' + b)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA', functions=len(changes), sha256=hashlib.sha256(out.read_bytes()).hexdigest())))
