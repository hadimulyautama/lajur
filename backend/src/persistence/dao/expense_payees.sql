WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT $1::jsonb->>'selected' AS selected
), found AS (
  SELECT k.id::text AS value, k.nama AS label, k.id::text IS NOT DISTINCT FROM input.selected AS chosen
  FROM scope CROSS JOIN input
  JOIN lajur.kontak k ON k.perusahaan_id = scope.perusahaan_id
  WHERE k.aktif OR k.id::text = input.selected
  ORDER BY chosen DESC, lower(k.nama), k.id
  LIMIT 80
)
SELECT jsonb_build_object('company_id', scope.perusahaan_id, 'items', coalesce(
  (SELECT jsonb_agg(jsonb_build_object('value', f.value, 'label', f.label)
     ORDER BY f.chosen DESC, lower(f.label), f.value) FROM found f), '[]'::jsonb))
FROM scope
