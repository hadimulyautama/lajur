WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'q' AS q, p->>'status' AS status, p->>'status' = 'semua' AS semua,
         (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), base AS MATERIALIZED (
  SELECT j.perusahaan_id, j.akar_id, j.nomor, j.referensi, j.interval_bulan, j.mulai, j.item
  FROM scope CROSS JOIN input
  JOIN lajur.jadwal_biaya_berulang58 j ON j.perusahaan_id = scope.perusahaan_id
  WHERE NOT EXISTS (SELECT FROM lajur.jadwal_biaya_berulang58 n
      WHERE (n.perusahaan_id, n.akar_id) = (j.perusahaan_id, j.akar_id) AND n.versi > j.versi)
    AND (input.q = '' OR strpos(lower(j.nomor || E'\n' || j.referensi), lower(btrim(input.q))) > 0)
), candidate AS MATERIALIZED (
  -- Without a status filter only the visible page needs its schedule state.
  SELECT b.* FROM base b
  ORDER BY b.mulai DESC, b.akar_id
  LIMIT (SELECT CASE WHEN semua THEN per_page END FROM input)
  OFFSET (SELECT CASE WHEN semua THEN (page - 1) * per_page ELSE 0 END FROM input)
), evaluated AS MATERIALIZED (
  SELECT c.*, lajur.status_biaya_berulang58(c.akar_id) AS state FROM candidate c
), matched AS (
  SELECT e.* FROM evaluated e CROSS JOIN input WHERE input.semua OR e.state->>'status' = input.status
), total AS (
  SELECT CASE WHEN input.semua THEN (SELECT count(*) FROM base) ELSE (SELECT count(*) FROM matched) END AS jumlah
  FROM input
), selected AS (
  SELECT m.* FROM matched m
  ORDER BY m.mulai DESC, m.akar_id
  LIMIT (SELECT per_page FROM input)
  OFFSET (SELECT CASE WHEN semua THEN 0 ELSE (page - 1) * per_page END FROM input)
), pelaksana AS (
  SELECT coalesce((SELECT CASE
      WHEN h.diperiksa_pada > clock_timestamp()
        OR h.diperiksa_pada < clock_timestamp() - interval '180 seconds' THEN 'belum_terkonfirmasi'
      WHEN h.status = 'siap' THEN 'siap' ELSE h.alasan END
    FROM lajur.kesehatan_biaya_berulang58 h WHERE h.perusahaan_id = scope.perusahaan_id),
    'belum_terkonfirmasi') AS worker
  FROM scope
), detail AS (
  SELECT s.*, s.state->>'tanggal_berikutnya' AS berikutnya,
         nullif(s.state->'pelaksanaan_terakhir', 'null'::jsonb) AS terakhir,
         (SELECT CASE WHEN bool_and(coalesce(x->>'jumlah', '') ~ '^[0-9]{1,16}([.][0-9]{1,2})?$')
            THEN trunc(sum(CASE WHEN x->>'jumlah' ~ '^[0-9]{1,16}([.][0-9]{1,2})?$'
              THEN (x->>'jumlah')::numeric * 100 END))::text END
          FROM jsonb_array_elements(s.item) x) AS jumlah
  FROM selected s
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', r.akar_id, 'number', r.nomor, 'reference', r.referensi,
        'interval_months', r.interval_bulan, 'amount_minor', r.jumlah, 'next_date', r.berikutnya,
        'due', coalesce(r.berikutnya::date <= (clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date, false),
        'last_run', CASE WHEN r.terakhir IS NOT NULL THEN jsonb_build_object(
            'date', r.terakhir->>'tanggal', 'succeeded', r.terakhir->>'jenis' = 'berhasil',
            'reason', CASE WHEN r.terakhir->>'jenis' <> 'berhasil' THEN r.terakhir->>'alasan' END,
            'document', CASE WHEN d.id IS NOT NULL
              THEN jsonb_build_object('value', d.id, 'label', d.nomor) END) END,
        'status', r.state->>'status', 'worker', pelaksana.worker) ORDER BY r.mulai DESC, r.akar_id)
      FROM detail r CROSS JOIN pelaksana
      LEFT JOIN lajur.draf_dokumen_biaya d
        ON (d.perusahaan_id, d.id) = (r.perusahaan_id, (r.terakhir->>'dokumen_id')::uuid)), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
