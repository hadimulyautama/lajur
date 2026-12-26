WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'stage' AS stage, p->>'q' AS q, p->>'status' AS status,
         p->>'status' = 'semua' AS semua,
         (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), base AS MATERIALIZED (
  SELECT d.perusahaan_id, d.id, d.jenis, d.nomor, v.tanggal, v.total_minor, v.pemasok_id, v.status,
         coalesce(v.snapshot->'pemasok'->>'nama', '') AS pemasok
  FROM scope CROSS JOIN input
  JOIN lajur.dokumen_pembelian65 d
    ON d.perusahaan_id = scope.perusahaan_id
   AND d.jenis = ANY(CASE input.stage
         WHEN 'penawaran' THEN ARRAY['penawaran']
         WHEN 'pemesanan' THEN ARRAY['pesanan']
         ELSE ARRAY['pesanan', 'pembelian'] END)
  JOIN LATERAL (
    SELECT x.pemasok_id, x.tanggal, x.total_minor, x.snapshot, x.status
    FROM lajur.versi_dokumen_pembelian65 x
    WHERE (x.perusahaan_id, x.dokumen_id) = (d.perusahaan_id, d.id)
    ORDER BY x.revisi DESC LIMIT 1
  ) v ON true
  WHERE EXISTS (
      SELECT FROM lajur.versi_dokumen_pembelian65 purpose
      WHERE (purpose.perusahaan_id, purpose.dokumen_id, purpose.revisi) = (d.perusahaan_id, d.id, 1)
        AND NOT (purpose.snapshot ? 'tujuan'))
    AND (input.q = '' OR strpos(lower(d.nomor || ' ' || coalesce(v.snapshot->'pemasok'->>'nama', '') || ' '
        || (v.snapshot->'isian'->'item')::text), lower(input.q)) > 0)
), candidate AS MATERIALIZED (
  -- Without a status filter only the visible page needs its balance.
  SELECT b.* FROM base b
  ORDER BY b.tanggal DESC, b.id
  LIMIT (SELECT CASE WHEN semua THEN per_page END FROM input)
  OFFSET (SELECT CASE WHEN semua THEN (page - 1) * per_page ELSE 0 END FROM input)
), evaluated AS MATERIALIZED (
  SELECT c.id, c.jenis, c.nomor, c.tanggal, c.pemasok_id, c.pemasok,
         CASE WHEN (s.balance->>'akui_aktif')::integer > 0
              THEN (s.balance->>'gross')::numeric ELSE c.total_minor END AS amount,
         CASE
           WHEN input.stage = 'penawaran' THEN
             CASE WHEN o.pesanan_id IS NOT NULL THEN 'dipesan' ELSE c.status END
           WHEN input.stage = 'pemesanan' OR c.status IN ('dibatalkan', 'dihapus') THEN c.status
           WHEN input.stage = 'penerimaan' OR (s.balance->>'akui_aktif')::integer = 0 THEN
             CASE r.status
               WHEN 'diterima' THEN CASE input.stage WHEN 'tagihan' THEN 'siap_ditagih' ELSE 'diterima' END
               WHEN 'dibatalkan' THEN 'penerimaan_dibatalkan'
               ELSE 'belum_diterima' END
           WHEN (s.balance->>'utang')::numeric = 0 THEN 'lunas'
           WHEN (s.balance->>'bayar')::numeric + (s.balance->>'alokasi')::numeric > 0 THEN 'sebagian'
           ELSE 'belum_dibayar'
         END AS status
  FROM candidate c CROSS JOIN input
  LEFT JOIN lajur.asal_pesanan_pembelian65 o
    ON (o.perusahaan_id, o.penawaran_id) = (c.perusahaan_id, c.id)
  LEFT JOIN LATERAL (
    SELECT x.status FROM lajur.penerimaan_pembelian65 x
    WHERE (x.perusahaan_id, x.dokumen_id) = (c.perusahaan_id, c.id)
    ORDER BY x.revisi DESC LIMIT 1
  ) r ON true
  CROSS JOIN LATERAL (
    SELECT CASE WHEN input.stage = 'tagihan' THEN lajur.saldo_pengadaan65('dokumen', c.id) END AS balance
  ) s
), matched AS (
  SELECT e.* FROM evaluated e CROSS JOIN input WHERE input.semua OR e.status = input.status
), total AS (
  SELECT CASE WHEN input.semua THEN (SELECT count(*) FROM base) ELSE (SELECT count(*) FROM matched) END AS jumlah
  FROM input
), selected AS (
  SELECT m.* FROM matched m
  ORDER BY m.tanggal DESC, m.id
  LIMIT (SELECT per_page FROM input)
  OFFSET (SELECT CASE WHEN semua THEN 0 ELSE (page - 1) * per_page END FROM input)
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', r.id, 'kind', r.jenis, 'number', r.nomor,
        'date', to_char(r.tanggal, 'YYYY-MM-DD'),
        'supplier', jsonb_build_object('value', r.pemasok_id, 'label', r.pemasok),
        'amount_minor', trunc(r.amount)::text,
        'status', r.status) ORDER BY r.tanggal DESC, r.id) FROM selected r), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
