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
), base AS MATERIALIZED (
  SELECT r.kode, r.nama, r.aktif, coalesce(sum(b.debit - b.kredit), 0) AS saldo
  FROM scope CROSS JOIN input JOIN kas k ON true
  JOIN lajur.rekening r ON r.perusahaan_id = scope.perusahaan_id AND r.kode = k.kode
  LEFT JOIN lajur.baris_jurnal b ON b.perusahaan_id = scope.perusahaan_id AND b.akun = r.kode
  WHERE (EXISTS (SELECT FROM lajur.baris_jurnal t WHERE t.perusahaan_id = scope.perusahaan_id AND t.akun = r.kode)
     OR (r.kode <> '1100' AND r.aktif AND NOT EXISTS (SELECT FROM lajur.rekening sub
        WHERE sub.perusahaan_id = scope.perusahaan_id AND sub.induk_kode = r.kode AND sub.aktif)))
    AND (input.q = '' OR strpos(lower(r.kode || E'\n' || r.nama), input.q) > 0)
  GROUP BY r.kode, r.nama, r.aktif
), total AS (
  SELECT count(*) AS jumlah FROM base
), selected AS MATERIALIZED (
  SELECT * FROM base ORDER BY kode
  LIMIT (SELECT per_page FROM input) OFFSET (SELECT (page - 1) * per_page FROM input)
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'code', s.kode, 'name', s.nama, 'active', s.aktif, 'balance_minor', trunc(s.saldo)::text,
        'reconcilable', to_regclass('lajur.kas_bank_alokasi') IS NOT NULL) ORDER BY s.kode) FROM selected s), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
