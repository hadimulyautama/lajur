-- The proof of recognition, depreciation and reversal is the one the native
-- register uses. A figure without that proof is withheld by the use case.
WITH scope AS MATERIALIZED (
  SELECT perusahaan_id FROM lajur.konteks()
), input AS MATERIALIZED (
  SELECT p->>'q' AS q, p->>'status' AS status, (p->>'page')::bigint AS page, (p->>'per_page')::bigint AS per_page
  FROM (SELECT $1::jsonb AS p) raw
), base AS MATERIALIZED (
  SELECT a.id, a.nomor, a.nama, a.kategori, a.mode, a.tanggal_tiba, a.tanggal_siap
  FROM scope CROSS JOIN input
  JOIN lajur.aset_register a ON a.perusahaan_id = scope.perusahaan_id
  CROSS JOIN LATERAL (SELECT EXISTS (SELECT FROM lajur.retur_aset_efektif74 d
      WHERE d.perusahaan_id = scope.perusahaan_id AND d.aset_id = a.id) AS diretur) x
  WHERE strpos(lower(a.nomor || ' ' || a.nama || ' ' || a.kategori), lower(input.q)) > 0
    AND CASE input.status
      WHEN 'semua' THEN true
      WHEN 'diretur' THEN x.diretur
      WHEN 'belum_tiba' THEN NOT x.diretur AND a.tanggal_tiba IS NULL
      WHEN 'belum_siap' THEN NOT x.diretur AND a.tanggal_tiba IS NOT NULL AND a.tanggal_siap IS NULL
      ELSE NOT x.diretur AND a.tanggal_siap IS NOT NULL END
), total AS (
  SELECT count(*) AS jumlah FROM base
), selected AS MATERIALIZED (
  SELECT * FROM base ORDER BY lower(nama), id
  LIMIT (SELECT per_page FROM input) OFFSET (SELECT (page - 1) * per_page FROM input)
), acquisition AS(
 SELECT h.perusahaan_id,h.aset_id,h.id FROM lajur.perolehan_nonstok_kandidat h
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND h.aset_id IN (SELECT id FROM selected) ),
 recognition AS(
 SELECT h.aset_id,count(*)AS n,sum(e.jumlah)AS amount,bool_and(EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =(e.perusahaan_id,e.jurnal_id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('AT',e.id,'catat')
 AND number.asal_jurnal IS NOT DISTINCT FROM NULL::uuid
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))=CASE WHEN e.snapshot->>'kontrak_ppn'='66'AND (e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint>0 THEN 3 ELSE 2 END
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->>'debit',e.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->>'kredit',0,CASE WHEN e.snapshot->>'kontrak_ppn'='66'THEN(e.snapshot->'ppn_unit'->>'bruto')::bigint ELSE e.jumlah END))AND(e.snapshot->>'kontrak_ppn'IS DISTINCT FROM'66'OR(
 (e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint>=0 AND(e.snapshot->'ppn_unit'->>'basis')::bigint=e.jumlah
 AND(e.snapshot->'ppn_unit'->>'bruto')::bigint=e.jumlah+(e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint
 AND(e.snapshot->'ppn_unit'->>'bruto')::bigint=(e.snapshot->'ppn_unit'->>'neto')::bigint+(e.snapshot->'ppn_unit'->>'ppn')::bigint
 AND(e.snapshot->'ppn_unit'->>'akun_aset',e.snapshot->'ppn_unit'->>'akun_utang')=(e.snapshot->>'debit',e.snapshot->>'kredit')
 AND EXISTS(SELECT FROM lajur.pengakuan_unit_pembelian65 x JOIN lajur.peristiwa_pembelian_aset65 p
 ON(p.perusahaan_id,p.id,p.dokumen_id)=(x.perusahaan_id,x.peristiwa_id,x.dokumen_id)
 WHERE(x.perusahaan_id,x.pengakuan_anak,x.unit_id,x.basis)=(e.perusahaan_id,e.id,(e.snapshot->'ppn_unit'->>'unit')::uuid,e.jumlah)
 AND p.jenis='akui'AND p.snapshot->>'kontrak_ppn'='66'
 AND EXISTS(SELECT FROM jsonb_array_elements(p.snapshot->'basis_unit')b WHERE b=e.snapshot->'ppn_unit'))
 AND((e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint=0 OR((e.snapshot->'ppn_unit'->>'akun_pajak')<>ALL(ARRAY[e.snapshot->>'debit',e.snapshot->>'kredit',e.snapshot->'ppn_unit'->>'akun_dp'])
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->'ppn_unit'->>'akun_pajak',(e.snapshot->'ppn_unit'->>'ppn_masukan')::bigint,0))))))))AS valid
 FROM acquisition h JOIN lajur.event_nonstok_kandidat e
 ON(e.perusahaan_id,e.perolehan_id,e.jenis)=(h.perusahaan_id,h.id,'akui')
 WHERE NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(e.perusahaan_id,e.id))
 GROUP BY h.aset_id),
 depreciation AS(
 SELECT e.aset_id,sum(e.jumlah)AS amount,bool_and(EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =(e.perusahaan_id,e.jurnal_id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('SUSUT',e.id,'catat')
 AND number.asal_jurnal IS NOT DISTINCT FROM NULL::uuid
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))=2
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->'binding'->'profil'->>'akun_beban',e.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,e.snapshot->'binding'->'profil'->>'akun_akumulasi',0,e.jumlah))))AS valid
 FROM lajur.entry_susut_kandidat e WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND e.aset_id IN (SELECT id FROM selected)
 GROUP BY e.aset_id),
 reversed AS(
 SELECT r.aset_id,sum(r.jumlah)AS amount,
 bool_and(r.snapshot->'entry'=to_jsonb(e)AND r.jumlah=e.jumlah AND r.tanggal=e.tanggal AND(EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =(r.perusahaan_id,r.jurnal_id,r.tanggal,r.permintaan_id,r.pengguna_id,r.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('SUSUT',r.id,'balik')
 AND number.asal_jurnal IS NOT DISTINCT FROM r.asal_id
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))=2
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,r.snapshot->'entry'->'snapshot'->'binding'->'profil'->>'akun_akumulasi',r.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,r.snapshot->'entry'->'snapshot'->'binding'->'profil'->>'akun_beban',0,r.jumlah)))))AS valid
 FROM lajur.koreksi_susut_kandidat r JOIN lajur.entry_susut_kandidat e
 ON(e.perusahaan_id,e.aset_id,e.id)=(r.perusahaan_id,r.aset_id,r.asal_id)
 WHERE r.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND r.aset_id IN (SELECT id FROM selected) GROUP BY r.aset_id),
buku AS MATERIALIZED (
  SELECT h.aset_id,h.id AS perolehan_id,coalesce(rec.n,0) AS jumlah_akui,rec.amount AS diakui,coalesce(dep.amount,0)-coalesce(inv.amount,0) AS susut,
 coalesce(rec.valid,false)AND coalesce(dep.valid,true)AND coalesce(inv.valid,true) AS sah
 FROM acquisition h LEFT JOIN recognition rec ON rec.aset_id=h.aset_id
 LEFT JOIN depreciation dep ON dep.aset_id=h.aset_id LEFT JOIN reversed inv ON inv.aset_id=h.aset_id
), retur AS MATERIALIZED (
  SELECT d.aset_id, jsonb_agg(jsonb_build_object('acquisition_id', d.perolehan_id, 'cost', d.biaya_perolehan::text,
    'accumulated', d.akumulasi_dilepas::text, 'carrying', d.nilai_buku_dilepas::text,
    'gain', d.laba::text, 'vat', d.ppn_dikembalikan::text)) AS isi
  FROM scope JOIN lajur.retur_aset_efektif74 d ON d.perusahaan_id = scope.perusahaan_id
  WHERE d.aset_id IN (SELECT id FROM selected) GROUP BY d.aset_id
), target AS MATERIALIZED (
  SELECT s.id, b.perolehan_id FROM selected s JOIN buku b ON b.aset_id = s.id
  WHERE b.jumlah_akui = 1 AND s.mode IN ('dengan', 'tanpa') AND NOT EXISTS (SELECT FROM retur r WHERE r.aset_id = s.id)
), penyesuaian AS MATERIALIZED (
  SELECT t.id, lajur.snapshot_perolehan_aset62(t.perolehan_id, NULL::uuid, 'buku_penyesuaian', '{}'::jsonb, NULL::uuid) AS b
  FROM target t
), jadwal AS MATERIALIZED (
  SELECT s.id, lajur.status_susut_aset63(s.id) AS b FROM selected s
  WHERE s.mode = 'dengan' AND NOT EXISTS (SELECT FROM retur r WHERE r.aset_id = s.id)
)
SELECT jsonb_build_object(
  'company_id', scope.perusahaan_id,
  'documents', jsonb_build_object(
    'items', coalesce((SELECT jsonb_agg(jsonb_build_object(
        'id', s.id, 'number', s.nomor, 'name', s.nama, 'category', s.kategori, 'mode', s.mode,
        'arrived', s.tanggal_tiba IS NOT NULL, 'ready', s.tanggal_siap IS NOT NULL,
        'acquisition', CASE WHEN b.aset_id IS NOT NULL THEN jsonb_build_object('id', b.perolehan_id,
          'recognitions', b.jumlah_akui, 'recognized', b.diakui::text, 'depreciated', b.susut::text, 'proven', b.sah) END,
        'returns', coalesce(r.isi, '[]'::jsonb),
        'adjusted', CASE WHEN p.id IS NOT NULL THEN jsonb_build_object('asset', p.b->'asset', 'company', p.b->'company',
          'version', p.b->'version', 'cost', p.b->'cost', 'accumulated', p.b->'accumulated',
          'book_value', p.b->'book_value', 'book_verified', p.b->'book_verified',
          'pending_count', p.b->'pending_source_count', 'pending_minor', p.b->'pending_source_minor') END,
        'schedule', j.b->>'status', 'next_date', j.b->>'tanggal_berikutnya'
      ) ORDER BY lower(s.nama), s.id)
      FROM selected s LEFT JOIN buku b ON b.aset_id = s.id LEFT JOIN retur r ON r.aset_id = s.id
      LEFT JOIN penyesuaian p ON p.id = s.id LEFT JOIN jadwal j ON j.id = s.id), '[]'::jsonb),
    'pagination', jsonb_build_object(
      'page', input.page, 'per_page', input.per_page,
      'more', input.page * input.per_page < total.jumlah, 'total', total.jumlah)))
FROM scope CROSS JOIN input CROSS JOIN total
