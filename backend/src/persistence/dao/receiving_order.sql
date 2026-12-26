WITH source AS MATERIALIZED (
  SELECT lajur.baca_penerimaan_barang68($1::text, $2::jsonb) AS d
), scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
)
SELECT jsonb_set(source.d, '{items}', (
  SELECT jsonb_agg(i.item || jsonb_build_object(
      'order_price_minor', ((line.r->'isian'->>'harga')::numeric * 100)::bigint::text,
      'tax_mode', line.r->'isian'->>'mode_pajak') ORDER BY i.n)
  FROM jsonb_array_elements(source.d->'items') WITH ORDINALITY i(item, n)
  LEFT JOIN jsonb_array_elements(v.snapshot->'item') line(r)
    ON line.r->'isian'->>'id' = i.item->>'id'))
FROM source CROSS JOIN scope
JOIN lajur.versi_dokumen_pembelian65 v
  ON (v.perusahaan_id, v.dokumen_id, v.revisi) = (scope.perusahaan_id,
    (source.d#>>'{summary,id}')::uuid, (source.d#>>'{summary,revision}')::integer)
