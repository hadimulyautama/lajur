WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), document AS MATERIALIZED (
  SELECT d.id, d.jenis, d.nomor, v.status, v.pemasok_id,
         v.snapshot->'pemasok'->>'nama' AS pemasok,
         EXISTS (
           SELECT FROM lajur.versi_dokumen_pembelian65 purpose
           WHERE (purpose.perusahaan_id, purpose.dokumen_id, purpose.revisi) = (d.perusahaan_id, d.id, 1)
             AND purpose.snapshot->>'tujuan' = 'stok') AS stok
  FROM scope
  JOIN lajur.dokumen_pembelian65 d
    ON d.perusahaan_id = scope.perusahaan_id AND d.id = ($1::jsonb->>'id')::uuid
  JOIN LATERAL (
    SELECT x.status, x.pemasok_id, x.snapshot
    FROM lajur.versi_dokumen_pembelian65 x
    WHERE (x.perusahaan_id, x.dokumen_id) = (d.perusahaan_id, d.id)
    ORDER BY x.revisi DESC LIMIT 1
  ) v ON true
), balance AS MATERIALIZED (
  -- The posting functions keep this balance; nothing is recalculated here.
  SELECT (b->>'dp')::numeric::bigint AS sisa, coalesce((b->>'refund_dp')::numeric, 0)::bigint AS kembali,
         (b->>'alokasi')::numeric::bigint AS alokasi, (b->>'gross')::numeric::bigint AS gross,
         (b->>'bayar')::numeric::bigint AS bayar, (b->>'utang')::numeric::bigint AS utang,
         (b->>'akui_aktif')::integer > 0 AS diakui
  FROM (SELECT lajur.saldo_pengadaan65('dokumen', id) AS b FROM document) raw
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'payments', jsonb_build_object(
    'id', document.id, 'scope', CASE WHEN document.stok THEN 'goods_order' ELSE 'asset_purchase' END,
    'kind', document.jenis, 'number', document.nomor, 'status', document.status,
    'supplier', jsonb_build_object('value', document.pemasok_id, 'label', coalesce(document.pemasok, '')),
    'advance_minor', (balance.sisa + balance.kembali + balance.alokasi)::text,
    'allocated_minor', balance.alokasi::text, 'refunded_minor', balance.kembali::text,
    'advance_remaining_minor', balance.sisa::text, 'invoiced', balance.diakui,
    'gross_minor', balance.gross::text, 'paid_minor', balance.bayar::text,
    'payable_minor', balance.utang::text))
FROM scope CROSS JOIN document CROSS JOIN balance
