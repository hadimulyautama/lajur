-- Read-only schema74 projection. No executable-queue/heartbeat source is used.
WITH p AS (
 SELECT ($1->>'company_id')::uuid company,($1->>'from')::date s,($1->>'to')::date e,
 (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date today,
 ($1->>'page')::int page,($1->>'account_page')::int account_page,($1->>'per_page')::int per_page
), bounds AS(SELECT *,least(e,today)cutoff FROM p),
 j AS MATERIALIZED(SELECT x.* FROM lajur.jurnal x,bounds p WHERE x.perusahaan_id=p.company AND x.tanggal<=p.cutoff),
 ledger AS MATERIALIZED(
 SELECT b.akun,r.nama,r.kategori,
 coalesce(sum(b.debit::numeric-b.kredit)FILTER(WHERE j.tanggal<p.s),0)opening,
 coalesce(sum(b.debit::numeric)FILTER(WHERE j.tanggal>=p.s),0)debit,
 coalesce(sum(b.kredit::numeric)FILTER(WHERE j.tanggal>=p.s),0)credit,
 sum(b.debit::numeric-b.kredit)ending
 FROM j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)CROSS JOIN bounds p GROUP BY b.akun,r.nama,r.kategori
), journal_sums AS(SELECT j.id,sum(b.debit::numeric)d,sum(b.kredit::numeric)c FROM j
 JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)GROUP BY j.id),
 prepaid AS(SELECT DISTINCT ON(d.akar_id)d.* FROM lajur.biaya_dimuka d,bounds p WHERE d.perusahaan_id=p.company ORDER BY d.akar_id,d.versi DESC),
 recurring AS(SELECT DISTINCT ON(d.akar_id)d.* FROM lajur.jadwal_biaya_berulang58 d,bounds p WHERE d.perusahaan_id=p.company ORDER BY d.akar_id,d.versi DESC),
 plans AS(
 SELECT 'prepaid41'::text module,d.perusahaan_id,d.akar_id document_id,d.id version_id,d.versi::int version,d.nomor label,
 d.mulai,d.jumlah_bulan::int months,1::int interval_months,NULL::date ends, d.nilai::numeric total,NULL::numeric residual
 FROM prepaid d WHERE d.aksi<>'hapus'
 UNION ALL
 SELECT 'biaya58',d.perusahaan_id,d.akar_id,d.id,d.versi::int,d.nomor,d.mulai,100000,d.interval_bulan::int,d.selesai,NULL,NULL
 FROM recurring d WHERE d.aktif AND d.aksi<>'hapus'
 UNION ALL
 SELECT 'aset62',d.perusahaan_id,d.aset_id,d.rencana_id,d.versi::int,coalesce(nullif(a.nomor,''),a.nama),d.pertama,d.jumlah_bulan,1,
 (SELECT min((h.payload->'data'->>'efektif')::date)-1 FROM lajur.audit_rencana_susut_kandidat h
 WHERE(h.perusahaan_id,h.aset_id,h.aksi)=(d.perusahaan_id,d.aset_id,'hentikan')),r.basis::numeric,(r.konfigurasi->>'residu')::numeric
 FROM lajur.jadwal_susut63 d JOIN lajur.rencana_susut_aset_kandidat r ON(r.perusahaan_id,r.aset_id,r.id)=(d.perusahaan_id,d.aset_id,d.rencana_id)
 JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(d.perusahaan_id,d.aset_id)CROSS JOIN bounds p WHERE d.perusahaan_id=p.company
), indexed AS(
 -- One canonical projection for both a monthly preview and a whole period.
 -- Bounds may start mid-month; due filtering below preserves the exact dates.
 SELECT d.*,p.s,p.cutoff,m.month_start,
 ((extract(year FROM m.month_start)::int-extract(year FROM d.mulai)::int)*12+extract(month FROM m.month_start)::int-extract(month FROM d.mulai)::int)diff
 FROM plans d CROSS JOIN bounds p CROSS JOIN LATERAL
 generate_series(date_trunc('month',p.s::timestamp),date_trunc('month',p.cutoff::timestamp),interval '1 month')m(month_start)
), occurrences AS MATERIALIZED(
 SELECT d.*,(d.diff/d.interval_months+1)::int ordinal,
 (d.month_start+ (least(extract(day FROM d.mulai)::int,extract(day FROM(d.month_start+interval'1 month -1 day'))::int)-1)*interval '1 day')::date book_date,
 CASE WHEN module='prepaid41' THEN CASE WHEN diff+1=months THEN total-trunc(total/months)*(months-1)ELSE trunc(total/months)END
 WHEN module='aset62' THEN round((total-residual)*(diff+1)/months)-round((total-residual)*diff/months)ELSE NULL END expected_amount
 FROM indexed d WHERE d.diff>=0 AND mod(d.diff,d.interval_months)=0 AND d.diff/d.interval_months<d.months
), due AS MATERIALIZED(SELECT * FROM occurrences WHERE book_date BETWEEN s AND cutoff AND(ends IS NULL OR book_date<=ends)),
 receipts AS(
 SELECT 'prepaid41'::text module,x.perusahaan_id,x.akar_id document_id,x.versi_id version_id,x.ordinal,x.tanggal book_date,
 x.jenis kind,x.nilai::numeric amount,x.jurnal_id journal_id,x.alasan reason,x.waktu attempted_at FROM lajur.pengakuan_biaya_dimuka x,bounds p WHERE x.perusahaan_id=p.company AND x.tanggal BETWEEN p.s AND p.cutoff
 UNION ALL
 SELECT 'biaya58',x.perusahaan_id,x.akar_id,x.versi_id,x.ordinal,x.tanggal,x.jenis,NULL,x.jurnal_id,x.alasan,x.waktu
 FROM lajur.pelaksanaan_biaya_berulang58 x,bounds p WHERE x.perusahaan_id=p.company AND x.tanggal BETWEEN p.s AND p.cutoff
 UNION ALL
 SELECT 'aset62',x.perusahaan_id,x.aset_id,d.rencana_id,x.ordinal,x.tanggal,x.jenis,x.jumlah::numeric,x.jurnal_id,x.alasan,x.waktu
 FROM lajur.pelaksanaan_susut63 x JOIN lajur.jadwal_susut63 d ON(d.perusahaan_id,d.aset_id)=(x.perusahaan_id,x.aset_id)CROSS JOIN bounds p WHERE x.perusahaan_id=p.company AND x.tanggal BETWEEN p.s AND p.cutoff
), asset_corrections AS MATERIALIZED(
 -- Typed original-entry/correction relationship, never a memo or worker status.
 SELECT DISTINCT ON(c.perusahaan_id,c.aset_id)c.perusahaan_id,c.aset_id,c.id,c.jurnal_id,c.waktu
 FROM lajur.koreksi_susut_kandidat c JOIN lajur.entry_susut_kandidat original_entry
 ON(original_entry.perusahaan_id,original_entry.aset_id,original_entry.id)=(c.perusahaan_id,c.aset_id,c.asal_id)
 CROSS JOIN bounds p WHERE c.perusahaan_id=p.company AND c.tanggal<=p.cutoff
 ORDER BY c.perusahaan_id,c.aset_id,c.tanggal DESC,c.waktu DESC,c.id DESC
), evidence AS MATERIALIZED(
 SELECT d.*,CASE WHEN correction.id IS NOT NULL THEN 'dikoreksi' ELSE x.kind END last_kind,
 CASE WHEN correction.id IS NOT NULL THEN 'Penyusutan mempunyai pembalik tertaut. Tinjau rencana; Sistem tidak memposting ulang otomatis.' ELSE x.reason END reason,
 greatest(x.attempted_at,correction.waktu)attempted_at,x.journal_id,x.amount,
 correction.id correction_id,correction.jurnal_id correction_journal_id,
 (correction.id IS NULL AND(EXISTS(SELECT FROM receipts ok JOIN j ON(j.perusahaan_id,j.id,j.tanggal)=(ok.perusahaan_id,ok.journal_id,ok.book_date)
 JOIN journal_sums sums ON sums.id=j.id AND sums.d=sums.c AND sums.d>0
 WHERE(ok.module,ok.perusahaan_id,ok.document_id,ok.ordinal,ok.book_date)=(d.module,d.perusahaan_id,d.document_id,d.ordinal,d.book_date)
 AND(ok.module='biaya58' OR ok.version_id=d.version_id)AND ok.kind='berhasil'
 AND(ok.module='biaya58'OR ok.amount=d.expected_amount AND sums.d=ok.amount))
 OR(d.module='aset62'AND d.expected_amount=0 AND EXISTS(SELECT FROM receipts ok
 WHERE(ok.module,ok.perusahaan_id,ok.document_id,ok.version_id,ok.ordinal,ok.book_date,ok.kind)=(d.module,d.perusahaan_id,d.document_id,d.version_id,d.ordinal,d.book_date,'nol')AND ok.amount=0 AND ok.journal_id IS NULL))))completed
 FROM due d LEFT JOIN LATERAL(SELECT * FROM receipts x WHERE(x.module,x.perusahaan_id,x.document_id,x.ordinal,x.book_date)=(d.module,d.perusahaan_id,d.document_id,d.ordinal,d.book_date)
 ORDER BY x.attempted_at DESC LIMIT 1)x ON true
 LEFT JOIN asset_corrections correction ON d.module='aset62'AND(correction.perusahaan_id,correction.aset_id)=(d.perusahaan_id,d.document_id)
), pending AS MATERIALIZED(SELECT * FROM evidence WHERE NOT completed),
 ledger_page AS(SELECT * FROM ledger ORDER BY akun LIMIT(SELECT per_page FROM bounds)OFFSET(SELECT(account_page-1)::bigint*per_page FROM bounds)),
 due_page AS(SELECT * FROM pending ORDER BY book_date,module,document_id,ordinal LIMIT(SELECT per_page FROM bounds)OFFSET(SELECT(page-1)::bigint*per_page FROM bounds))
SELECT jsonb_build_object(
 'company_id',p.company,'from',p.s,'to',p.e,'cutoff',p.cutoff,'server_business_day',p.today,'page',p.page,'account_page',p.account_page,'per_page',p.per_page,
 'journal_count',(SELECT count(*)FROM j WHERE tanggal>=p.s),'invalid_journal_count',(SELECT count(*)FROM journal_sums WHERE d<>c OR d IS NULL),
 'total_accounts',(SELECT count(*)FROM ledger),'total_outstanding',(SELECT count(*)FROM pending),
 'inactive_plan_count',(SELECT count(*)FROM recurring WHERE NOT aktif AND aksi<>'hapus'AND mulai<=p.cutoff AND(selesai IS NULL OR selesai>=p.s)),
 'opening_minor',coalesce((SELECT sum(opening)::text FROM ledger),'0'),'debit_minor',coalesce((SELECT sum(debit)::text FROM ledger),'0'),
 'credit_minor',coalesce((SELECT sum(credit)::text FROM ledger),'0'),'ending_minor',coalesce((SELECT sum(ending)::text FROM ledger),'0'),
 'accounts',coalesce((SELECT jsonb_agg(jsonb_build_object('code',akun,'name',nama,'category',kategori,'opening_minor',opening::text,'debit_minor',debit::text,'credit_minor',credit::text,'ending_minor',ending::text)ORDER BY akun)FROM ledger_page),'[]'::jsonb),
 'outstanding',coalesce((SELECT jsonb_agg(jsonb_build_object('company_id',perusahaan_id,'module',module,'document_id',document_id,'version',version,'ordinal',ordinal,'book_date',book_date,'label',label,'last_kind',last_kind,'reason',coalesce(reason,''),'journal_id',journal_id,'journal_valid',EXISTS(SELECT FROM j JOIN journal_sums v ON v.id=j.id WHERE j.id=due_page.journal_id AND j.perusahaan_id=due_page.perusahaan_id AND j.tanggal=due_page.book_date AND v.d=v.c AND v.d>0 AND(due_page.module='biaya58'OR v.d=due_page.amount)),'amount_minor',amount::text,'expected_minor',expected_amount::text,'attempted_at',attempted_at)ORDER BY book_date,module,document_id,ordinal)FROM due_page),'[]'::jsonb),
 'snapshot_fingerprint',encode(sha256(convert_to(jsonb_build_array(p.company,p.s,p.cutoff,(SELECT count(*)FROM j),(SELECT max(diposting_pada)FROM j),(SELECT jsonb_agg(to_jsonb(l)ORDER BY akun)FROM ledger l),(SELECT jsonb_agg(jsonb_build_array(module,document_id,version,ordinal,book_date,last_kind,attempted_at,correction_id,correction_journal_id)ORDER BY module,document_id,ordinal)FROM evidence))::text,'UTF8')),'hex'))
FROM bounds p
