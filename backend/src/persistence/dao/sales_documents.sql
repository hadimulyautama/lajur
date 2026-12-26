WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'stage' AS stage, p->>'status' AS status, lower(btrim(p->>'q')) AS q,
         (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), dokumen AS (
  -- Only the latest version of each document; the stage test runs once per branch.
  SELECT v.akar_id AS id, r.nomor, v.tanggal, v.jatuh_tempo, v.status, r.tahun, r.urutan,
         v.snapshot->'pelanggan'->>'nama' AS pelanggan, v.snapshot->'isian'->>'referensi' AS referensi,
         v.total_minor::numeric AS total, NULL::text AS pesanan, NULL::text AS barang,
         NULL::numeric AS jumlah, NULL::text AS satuan
  FROM scope
  JOIN lajur.versi_penawaran43 v ON v.perusahaan_id = scope.perusahaan_id
  JOIN lajur.penawaran43 r ON (r.perusahaan_id, r.id) = (v.perusahaan_id, v.akar_id)
  WHERE (SELECT stage FROM input) = 'penawaran'
    AND NOT EXISTS (SELECT FROM lajur.versi_penawaran43 n
      WHERE (n.perusahaan_id, n.akar_id) = (v.perusahaan_id, v.akar_id) AND n.revisi > v.revisi)
  UNION ALL
  SELECT v.akar_id, r.nomor, v.tanggal, v.jatuh_tempo, v.status, r.tahun, r.urutan,
         v.snapshot->'pelanggan'->>'nama', v.snapshot->'isian'->>'referensi',
         v.total_minor::numeric, NULL, NULL, NULL, NULL
  FROM scope
  JOIN lajur.versi_pemesanan44 v ON v.perusahaan_id = scope.perusahaan_id
  JOIN lajur.pemesanan44 r ON (r.perusahaan_id, r.id) = (v.perusahaan_id, v.akar_id)
  WHERE (SELECT stage FROM input) = 'pemesanan'
    AND NOT EXISTS (SELECT FROM lajur.versi_pemesanan44 n
      WHERE (n.perusahaan_id, n.akar_id) = (v.perusahaan_id, v.akar_id) AND n.revisi > v.revisi)
  UNION ALL
  SELECT v.akar_id, r.nomor, v.tanggal, NULL, CASE WHEN v.aksi = 'hapus' THEN 'dihapus' ELSE 'tercatat' END,
         r.tahun, r.urutan, v.snapshot->'pesanan'->'pelanggan'->>'nama', v.referensi, NULL,
         coalesce(v.snapshot->'pesanan'->>'nomor', ''), coalesce(v.snapshot->'item'->>'nama', ''),
         coalesce((v.snapshot->'item'->>'jumlah')::numeric, v.jumlah),
         coalesce(v.snapshot->'item'->>'satuan', v.satuan)
  FROM scope
  JOIN lajur.versi_pengiriman46 v ON v.perusahaan_id = scope.perusahaan_id
  JOIN lajur.pengiriman46 r ON (r.perusahaan_id, r.id) = (v.perusahaan_id, v.akar_id)
  WHERE (SELECT stage FROM input) = 'pengiriman'
    AND NOT EXISTS (SELECT FROM lajur.versi_pengiriman46 n
      WHERE (n.perusahaan_id, n.akar_id) = (v.perusahaan_id, v.akar_id) AND n.revisi > v.revisi)
  UNION ALL
  SELECT f.id, f.nomor, f.tanggal, f.jatuh_tempo,
         CASE WHEN f.jurnal_id IS NULL THEN 'draf' ELSE 'diposting' END, 0, 0,
         coalesce(f.nama_pelanggan, c.nama), NULL, coalesce(f.total, 0)::numeric, NULL, NULL, NULL, NULL
  FROM scope
  JOIN lajur.faktur_jasa_aktif f ON f.perusahaan_id = scope.perusahaan_id
  JOIN lajur.kontak c ON (c.perusahaan_id, c.id) = (f.perusahaan_id, f.pelanggan_id)
  WHERE (SELECT stage FROM input) = 'jasa'
), matched AS MATERIALIZED (
  SELECT d.*, row_number() OVER (ORDER BY d.tanggal DESC, d.tahun DESC, d.urutan DESC, d.id) AS posisi
  FROM dokumen d CROSS JOIN input
  WHERE CASE WHEN input.status IS NULL THEN d.status <> 'dihapus' ELSE d.status = input.status END
    AND (input.q = '' OR strpos(lower(concat_ws(E'\n', d.nomor, d.pelanggan, d.referensi, d.pesanan)), input.q) > 0)
), total AS (
  SELECT count(*) AS jumlah FROM matched
), selected AS (
  SELECT m.* FROM matched m CROSS JOIN input
  WHERE m.posisi > (input.page - 1) * input.per_page AND m.posisi <= input.page * input.per_page
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', r.id, 'number', r.nomor, 'date', to_char(r.tanggal, 'YYYY-MM-DD'),
        'due_date', to_char(r.jatuh_tempo, 'YYYY-MM-DD'), 'customer', coalesce(r.pelanggan, ''),
        'status', r.status, 'total_minor', trunc(r.total)::text,
        'remaining_minor', NULL, 'credit_minor', NULL,
        'delivery', CASE WHEN r.pesanan IS NOT NULL THEN jsonb_build_object(
          'order_number', r.pesanan, 'item', r.barang,
          'quantity', trim_scale(r.jumlah)::text, 'unit', r.satuan) END
      ) ORDER BY r.posisi) FROM selected r), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
