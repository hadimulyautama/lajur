WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'q' AS q, (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), base AS MATERIALIZED (
  SELECT d.akar_id, d.id, d.nomor, d.referensi, d.tanggal, d.waktu,
         CASE WHEN d.aksi = 'hapus' THEN 0 ELSE d.nilai END AS nilai
  FROM scope CROSS JOIN input
  JOIN lajur.biaya_dimuka d ON d.perusahaan_id = scope.perusahaan_id
  WHERE NOT EXISTS (SELECT FROM lajur.biaya_dimuka n
      WHERE (n.perusahaan_id, n.akar_id) = (d.perusahaan_id, d.akar_id) AND n.versi > d.versi)
    AND (input.q = '' OR strpos(lower(d.nomor || E'\n' || d.referensi), lower(btrim(input.q))) > 0)
), total AS (
  SELECT count(*) AS jumlah FROM base
), selected AS MATERIALIZED (
  SELECT b.* FROM base b
  ORDER BY b.waktu DESC, b.id DESC
  LIMIT (SELECT per_page FROM input) OFFSET (SELECT (page - 1) * per_page FROM input)
), evaluated AS MATERIALIZED (
  SELECT s.*, lajur.status_biaya_dimuka38(s.akar_id) AS state FROM selected s
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', r.akar_id, 'number', r.nomor, 'reference', r.referensi,
        'date', to_char(r.tanggal, 'YYYY-MM-DD'), 'amount_minor', r.nilai::text,
        'recognized_minor', trunc((r.state->>'diakui')::numeric)::text,
        'remaining_minor', trunc((r.state->>'sisa')::numeric)::text,
        'next_date', r.state->>'berikutnya',
        'overdue', coalesce(r.state->>'pelaksana' = 'sistem'
          AND (r.state->>'berikutnya')::date < (clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date, false),
        'status', r.state->>'status',
        'failure_reason', r.state->'terakhir_gagal'->>'alasan',
        'retry_at', CASE WHEN (r.state->>'coba_lagi_setelah')::timestamptz > clock_timestamp()
          THEN to_char((r.state->>'coba_lagi_setelah')::timestamptz AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') END
      ) ORDER BY r.waktu DESC, r.id DESC) FROM evaluated r), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
