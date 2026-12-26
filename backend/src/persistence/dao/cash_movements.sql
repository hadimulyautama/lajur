WITH RECURSIVE scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT lower(btrim(p->>'q')) AS q, (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), kas(kode) AS (
  -- 1100 is the cash and bank group of the standard chart; follow its children.
  SELECT r.kode FROM scope JOIN lajur.rekening r ON r.perusahaan_id = scope.perusahaan_id
  WHERE r.kode = '1100' AND r.kategori = 'aset'
  UNION
  SELECT r.kode FROM scope JOIN lajur.rekening r ON r.perusahaan_id = scope.perusahaan_id
  JOIN kas k ON r.induk_kode = k.kode
  WHERE r.kategori = 'aset'
), total AS (
  SELECT count(*) AS jumlah
  FROM scope CROSS JOIN input
  JOIN lajur.baris_jurnal b ON b.perusahaan_id = scope.perusahaan_id AND b.akun = ANY (ARRAY(SELECT kode FROM kas))
  JOIN lajur.jurnal j ON (j.perusahaan_id, j.id) = (b.perusahaan_id, b.jurnal_id)
  JOIN lajur.rekening r ON (r.perusahaan_id, r.kode) = (b.perusahaan_id, b.akun)
  WHERE (input.q = '' OR strpos(lower(j.keterangan || E'\n' || r.kode || E'\n' || r.nama), input.q) > 0)
    /*visible*/
), selected AS MATERIALIZED (
  SELECT j.id, j.tanggal, j.diposting_pada, j.keterangan, b.urutan, b.debit, b.kredit, r.kode, r.nama
  FROM scope CROSS JOIN input
  JOIN lajur.baris_jurnal b ON b.perusahaan_id = scope.perusahaan_id AND b.akun = ANY (ARRAY(SELECT kode FROM kas))
  JOIN lajur.jurnal j ON (j.perusahaan_id, j.id) = (b.perusahaan_id, b.jurnal_id)
  JOIN lajur.rekening r ON (r.perusahaan_id, r.kode) = (b.perusahaan_id, b.akun)
  WHERE (input.q = '' OR strpos(lower(j.keterangan || E'\n' || r.kode || E'\n' || r.nama), input.q) > 0)
    /*visible*/
  ORDER BY j.tanggal DESC, j.diposting_pada DESC, j.id, b.urutan
  LIMIT (SELECT per_page FROM input) OFFSET (SELECT (page - 1) * per_page FROM input)
), evidence AS MATERIALIZED (
  /*evidence*/
), reversed AS MATERIALIZED (
  /*reversed*/
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'journal_id', s.id, 'line', s.urutan, 'date', to_char(s.tanggal, 'YYYY-MM-DD'), 'description', s.keterangan,
        'account_code', s.kode, 'account_name', s.nama,
        'in_minor', trunc(s.debit)::text, 'out_minor', trunc(s.kredit)::text,
        'reconciliation', CASE WHEN e.terpakai IS NULL THEN NULL
          WHEN e.terpakai > 0 AND s.id IN (SELECT asal FROM reversed) THEN 'perlu_tinjau'
          WHEN e.terpakai > 0 AND e.terpakai = abs(s.debit - s.kredit) THEN 'cocok'
          WHEN e.terpakai > 0 THEN 'sebagian'
          WHEN e.terbukti THEN 'belum_cocok' ELSE 'belum_diverifikasi' END
      ) ORDER BY s.tanggal DESC, s.diposting_pada DESC, s.id, s.urutan)
      FROM selected s LEFT JOIN evidence e ON (e.jurnal_id, e.urutan) = (s.id, s.urutan)), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
