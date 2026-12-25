WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'kind' AS kind, p->>'q' AS q, p->>'status' AS status,
         (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), matched AS MATERIALIZED (
  SELECT d.id, d.jenis, d.nomor, v.revisi, v.tanggal, v.total_minor,
         v.pemasok_id,
         v.snapshot->'pemasok'->>'nama' AS pemasok,
         coalesce((v.snapshot->>'belum_ditetapkan')::boolean, false) AS belum_ditetapkan,
         CASE WHEN s.pesanan_id IS NOT NULL THEN 'dipesan' ELSE v.status END AS status
  FROM scope CROSS JOIN input
  JOIN lajur.dokumen_pembelian65 d
    ON d.perusahaan_id = scope.perusahaan_id AND d.jenis = input.kind
  JOIN LATERAL (
    SELECT x.revisi, x.pemasok_id, x.tanggal, x.total_minor, x.snapshot, x.status
    FROM lajur.versi_dokumen_pembelian65 x
    WHERE (x.perusahaan_id, x.dokumen_id) = (d.perusahaan_id, d.id)
    ORDER BY x.revisi DESC LIMIT 1
  ) v ON true
  LEFT JOIN lajur.asal_pesanan_pembelian65 s
    ON (s.perusahaan_id, s.penawaran_id) = (d.perusahaan_id, d.id)
  WHERE EXISTS (
      SELECT FROM lajur.versi_dokumen_pembelian65 purpose
      WHERE (purpose.perusahaan_id, purpose.dokumen_id, purpose.revisi) = (d.perusahaan_id, d.id, 1)
        AND purpose.snapshot->>'tujuan' = 'stok')
    AND strpos(lower(d.nomor || ' ' || coalesce(v.snapshot->'pemasok'->>'nama', '') || ' '
        || (v.snapshot->'isian'->'item')::text), lower(input.q)) > 0
    AND (input.status = 'semua'
         OR CASE WHEN s.pesanan_id IS NOT NULL THEN 'dipesan' ELSE v.status END = input.status)
), total AS (
  SELECT count(*) AS jumlah FROM matched
), selected AS (
  SELECT m.* FROM matched m
  ORDER BY m.tanggal DESC, m.id
  LIMIT (SELECT per_page FROM input)
  OFFSET (SELECT (page - 1) * per_page FROM input)
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', r.id, 'kind', r.jenis, 'number', r.nomor, 'revision', r.revisi,
        'date', to_char(r.tanggal, 'YYYY-MM-DD'),
        'supplier', jsonb_build_object('value', r.pemasok_id, 'label', coalesce(r.pemasok, '')),
        'total_minor', r.total_minor::text, 'tax_undetermined', r.belum_ditetapkan,
        'status', r.status) ORDER BY r.tanggal DESC, r.id) FROM selected r), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
