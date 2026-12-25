WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'q' AS q, p->>'status' AS status, p->>'kind' AS jenis, p->>'order' AS urut,
         (p->>'from')::date AS mulai, (p->>'to')::date AS sampai, p->>'payee' AS penerima,
         (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), dokumen AS (
  -- Only the latest correction of a document that has not been removed.
  SELECT d.perusahaan_id, d.id, akar.nomor, d.nomor AS nomor_fisik, d.tanggal, d.referensi, d.item,
         jsonb_array_length(d.item) AS n, p.jurnal_id IS NOT NULL AS is_posted,
         asal.jadwal_akar_id IS NOT NULL AS berulang
  FROM scope CROSS JOIN input
  JOIN lajur.draf_dokumen_biaya d ON d.perusahaan_id = scope.perusahaan_id
  LEFT JOIN lajur.koreksi_dokumen_biaya prev
    ON (prev.perusahaan_id, prev.pengganti_id) = (d.perusahaan_id, d.id)
  JOIN lajur.draf_dokumen_biaya akar
    ON (akar.perusahaan_id, akar.id) = (d.perusahaan_id, coalesce(prev.akar_id, d.id))
  LEFT JOIN lajur.asal_biaya_berulang58 asal
    ON (asal.perusahaan_id, asal.dokumen_akar_id) = (d.perusahaan_id, akar.id)
  LEFT JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id, p.id) = (d.perusahaan_id, d.id)
  WHERE (input.mulai IS NULL OR d.tanggal >= input.mulai)
    AND (input.sampai IS NULL OR d.tanggal <= input.sampai)
    AND NOT EXISTS (SELECT FROM lajur.koreksi_dokumen_biaya nxt
      WHERE (nxt.perusahaan_id, nxt.asal_id) = (d.perusahaan_id, d.id))
    AND NOT EXISTS (SELECT FROM lajur.penghapusan_biaya hapus
      WHERE (hapus.perusahaan_id, hapus.akar_id) = (d.perusahaan_id, akar.id))
), saldo AS (
  SELECT i.perusahaan_id, i.dokumen_id, sum(i.jumlah) AS total,
         sum(CASE WHEN i.mode_bayar = 'langsung' THEN i.jumlah ELSE i.dibayar END) AS dibayar,
         sum(CASE WHEN i.mode_bayar = 'terutang' THEN i.jumlah - i.dibayar ELSE 0 END) AS sisa
  FROM lajur.item_biaya_terbaca i
  JOIN dokumen d ON (d.perusahaan_id, d.id) = (i.perusahaan_id, i.dokumen_id)
  GROUP BY i.perusahaan_id, i.dokumen_id
), penerima_baris AS (
  SELECT i.perusahaan_id, i.dokumen_id, i.penerima_id::text AS penerima_id, i.nama_penerima AS nama
  FROM lajur.item_biaya_terbaca i
  JOIN dokumen d ON (d.perusahaan_id, d.id) = (i.perusahaan_id, i.dokumen_id)
  WHERE d.is_posted
  UNION ALL
  SELECT d.perusahaan_id, d.id, x.item->>'penerima', coalesce(k.nama, 'Penerima tidak tersedia')
  FROM dokumen d CROSS JOIN LATERAL jsonb_array_elements(d.item) x(item)
  LEFT JOIN lajur.kontak k ON (k.perusahaan_id, k.id::text) = (d.perusahaan_id, x.item->>'penerima')
  WHERE NOT d.is_posted AND coalesce(x.item->>'penerima', '') <> ''
), orang AS (
  SELECT perusahaan_id, dokumen_id, array_agg(DISTINCT nama ORDER BY nama) AS nama,
         array_agg(DISTINCT penerima_id) AS ids
  FROM penerima_baris GROUP BY perusahaan_id, dokumen_id
), posisi AS (
  SELECT d.id, d.nomor, d.nomor_fisik, d.tanggal, d.referensi, d.n, d.berulang,
         coalesce(s.total, 0) AS total, coalesce(s.dibayar, 0) AS dibayar, coalesce(s.sisa, 0) AS sisa,
         coalesce(o.ids, ARRAY[]::text[]) AS penerima_ids,
         coalesce(array_to_string(o.nama, ', '), '') AS semua_penerima,
         CASE WHEN cardinality(o.nama) > 2
           THEN array_to_string(o.nama[1:2], ', ') || ' + ' || (cardinality(o.nama) - 2)::text || ' lainnya'
           ELSE coalesce(array_to_string(o.nama, ', '), '') END AS penerima,
         CASE WHEN NOT d.is_posted THEN 'draf'
           WHEN coalesce(s.sisa, 0) = 0 THEN 'lunas'
           WHEN coalesce(s.dibayar, 0) > 0 THEN 'sebagian'
           ELSE 'belum' END AS status
  FROM dokumen d
  LEFT JOIN saldo s ON (s.perusahaan_id, s.dokumen_id) = (d.perusahaan_id, d.id)
  LEFT JOIN orang o ON (o.perusahaan_id, o.dokumen_id) = (d.perusahaan_id, d.id)
), matched AS MATERIALIZED (
  SELECT d.*, row_number() OVER (ORDER BY
      CASE WHEN input.urut = 'tanggal_asc' THEN d.tanggal END ASC,
      CASE WHEN input.urut = 'jumlah_desc' THEN d.total END DESC,
      CASE WHEN input.urut = 'jumlah_asc' THEN d.total END ASC,
      CASE WHEN input.urut = 'nomor_asc' THEN d.nomor END ASC,
      d.tanggal DESC, d.id) AS posisi
  FROM posisi d CROSS JOIN input
  WHERE (input.status = 'semua' OR d.status = input.status)
    AND (input.jenis = 'semua' OR d.berulang = (input.jenis = 'berulang'))
    AND (input.penerima IS NULL OR input.penerima = ANY(d.penerima_ids))
    AND (input.q = '' OR strpos(lower(concat_ws(E'\n', d.nomor, d.nomor_fisik, d.referensi, d.semua_penerima)),
        lower(btrim(input.q))) > 0)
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
        'reference', r.referensi, 'payees', r.penerima, 'item_count', r.n,
        'recurring', r.berulang, 'status', r.status,
        'total_minor', trunc(r.total)::text, 'paid_minor', trunc(r.dibayar)::text,
        'remaining_minor', trunc(r.sisa)::text) ORDER BY r.posisi) FROM selected r), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
