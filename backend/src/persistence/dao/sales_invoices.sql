WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'status' AS status, btrim(p->>'q') AS q,
         (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), balance AS MATERIALIZED (
  -- The canonical reader owns receivable, credit and status; it returns one extra row.
  SELECT lajur.permintaan_penjualan56('daftar_tagihan47', jsonb_build_object(
      'page', page, 'size', per_page, 'query', q, 'status', coalesce(status, '')))->'data' AS rows
  FROM input
), akar AS (
  SELECT r.nomor, e.snapshot, e.aksi IN ('hapus', 'balik') AS dihapus
  FROM scope
  JOIN lajur.peristiwa_penjualan47 e ON e.perusahaan_id = scope.perusahaan_id AND e.jenis = 'tagihan'
  JOIN lajur.akar_penjualan47 r ON (r.perusahaan_id, r.id) = (e.perusahaan_id, e.akar_id)
  WHERE NOT EXISTS (SELECT FROM lajur.peristiwa_penjualan47 n
      WHERE (n.perusahaan_id, n.akar_id) = (e.perusahaan_id, e.akar_id) AND n.revisi > e.revisi)
  UNION ALL
  SELECT f.nomor, f.snapshot, false
  FROM scope JOIN lajur.faktur_barang_stok f ON f.perusahaan_id = scope.perusahaan_id
  WHERE NOT EXISTS (SELECT FROM lajur.peristiwa_penjualan47 e
      WHERE (e.perusahaan_id, e.akar_id, e.jenis) = (f.perusahaan_id, f.id, 'tagihan'))
), total AS (
  -- Payment status is not stored, so only unfiltered and removed lists are counted.
  SELECT CASE WHEN (SELECT status IS NULL OR status = 'dihapus' FROM input) THEN (
    SELECT count(*) FROM akar a CROSS JOIN input
    WHERE a.dihapus = (input.status IS NOT NULL)
      AND (input.q = '' OR strpos(lower(concat_ws(E'\n', a.nomor, a.snapshot->'pelanggan'->>'nama',
        coalesce(a.snapshot->'isian'->>'referensi', a.snapshot->>'referensi'))), lower(input.q)) > 0)) END AS jumlah
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', x.r->>'id', 'number', x.r->>'nomor', 'date', x.r->>'tanggal', 'due_date', NULL,
        'customer', coalesce(x.r->'snapshot'->'pelanggan'->>'nama', ''), 'status', x.r->>'status',
        'total_minor', trunc((x.r->>'total_minor')::numeric)::text,
        'remaining_minor', trunc((x.r->>'sisa_minor')::numeric)::text,
        'credit_minor', trunc((x.r->>'kredit_minor')::numeric)::text, 'delivery', NULL
      ) ORDER BY x.n)
      FROM jsonb_array_elements(balance.rows) WITH ORDINALITY x(r, n)
      WHERE x.n <= input.per_page), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', jsonb_array_length(balance.rows) > input.per_page, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN balance CROSS JOIN total
