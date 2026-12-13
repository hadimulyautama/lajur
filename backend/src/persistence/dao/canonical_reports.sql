-- One caller-owned RR/RO snapshot; no writer, private RPC or inferred purpose.
WITH RECURSIVE p AS(
 SELECT($1->>'company_id')::uuid company,($1->>'from')::date s,($1->>'to')::date requested_end,
 (clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date today,($1->>'page')::int page,($1->>'per_page')::int per_page,$1->>'kind'kind,coalesce($1->>'q','')q
 WHERE EXISTS(SELECT FROM lajur.konteks()k WHERE k.perusahaan_id=($1->>'company_id')::uuid)
),bounds AS(SELECT *,least(requested_end,today)cutoff FROM p),cash_codes(kode)AS(
 SELECT r.kode FROM lajur.rekening r,bounds p WHERE r.perusahaan_id=p.company AND r.kode='1100'AND r.kategori='aset'
 UNION SELECT r.kode FROM lajur.rekening r JOIN cash_codes c ON r.induk_kode=c.kode CROSS JOIN bounds p WHERE r.perusahaan_id=p.company AND r.kategori='aset'
),j AS MATERIALIZED(
 SELECT h.id,h.perusahaan_id,h.tanggal,h.diposting_pada FROM lajur.jurnal h,bounds p WHERE h.perusahaan_id=p.company AND h.tanggal<=p.cutoff AND h.diposting_pada IS NOT NULL
),lines AS MATERIALIZED(
 SELECT h.id,h.tanggal,b.urutan,b.akun,b.debit::numeric debit,b.kredit::numeric credit,c.kode IS NOT NULL is_cash FROM j h
 JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(h.perusahaan_id,h.id)LEFT JOIN cash_codes c ON c.kode=b.akun
),accounts AS MATERIALIZED(
 SELECT r.kode code,r.nama name,r.kategori category,r.aktif active,r.saldo_normal normal,r.induk_kode parent,sum(b.debit)debit,sum(b.credit)credit,count(*)line_count
 FROM lines b JOIN lajur.rekening r ON r.kode=b.akun CROSS JOIN bounds p WHERE r.perusahaan_id=p.company GROUP BY r.kode,r.nama,r.kategori,r.aktif,r.saldo_normal,r.induk_kode
),account_rows AS(SELECT *,CASE WHEN category='aset'THEN debit-credit ELSE credit-debit END amount FROM accounts),cash_j AS MATERIALIZED(
 SELECT h.id,h.tanggal,count(b.id)n,coalesce(sum(b.debit),0)d,coalesce(sum(b.credit),0)k,coalesce(sum(b.debit)FILTER(WHERE b.is_cash),0)cash_d,
 coalesce(sum(b.credit)FILTER(WHERE b.is_cash),0)cash_k,coalesce(bool_and(b.is_cash),false)pure FROM j h LEFT JOIN lines b ON b.id=h.id GROUP BY h.id,h.tanggal
),movements AS MATERIALIZED(
 SELECT c.*,coalesce(n.nomor,c.id::text)number FROM cash_j c CROSS JOIN bounds p LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(p.company,c.id)WHERE c.tanggal>=p.s AND c.cash_d+c.cash_k>0
),legacy AS MATERIALIZED(
 SELECT b.jurnal_id journal,b.akun_kas account,CASE WHEN i.jenis IN('stok','penerimaan')THEN'operating'WHEN i.jenis='aset'THEN'investing'END category,
 CASE WHEN b.jenis='balik'THEN b.jumlah ELSE 0 END::numeric d,CASE WHEN b.jenis='bayar'THEN b.jumlah ELSE 0 END::numeric k
 FROM lajur.pembayaran_pembelian b JOIN lajur.tagihan_pembelian65 i ON(i.perusahaan_id,i.id)=(b.perusahaan_id,b.tagihan_id)
 JOIN movements m ON(m.id,m.tanggal)=(b.jurnal_id,b.tanggal)CROSS JOIN bounds p WHERE b.perusahaan_id=p.company AND b.jenis IN('bayar','balik')
 UNION ALL
 -- Canonical view includes reversal legs; never union its underlying base.
 SELECT r.jurnal_id,r.akun_kas,'operating',greatest(r.jumlah,0)::numeric,greatest(-r.jumlah,0)::numeric
 FROM lajur.peristiwa_penerimaan_jasa r JOIN movements m ON(m.id,m.tanggal)=(r.jurnal_id,r.tanggal)CROSS JOIN bounds p WHERE r.perusahaan_id=p.company
),legacy_valid AS MATERIALIZED(
 SELECT l.journal,min(l.category)category FROM legacy l JOIN movements m ON m.id=l.journal GROUP BY l.journal
 HAVING count(*)=1 AND bool_and(l.category IS NOT NULL AND NOT m.pure AND(l.d,l.k)=(m.cash_d,m.cash_k)AND l.d+l.k>0 AND l.account IN(SELECT kode FROM cash_codes)
 AND(l.d,l.k)=(SELECT coalesce(sum(b.debit),0),coalesce(sum(b.credit),0)FROM lines b WHERE b.id=l.journal AND b.akun=l.account))
),batch_ids AS(
 SELECT id,(row_number()OVER(ORDER BY id)-1)/500 batch FROM movements m WHERE NOT m.pure AND NOT EXISTS(SELECT FROM legacy l WHERE l.journal=m.id)
),batches AS(SELECT batch,jsonb_agg(id ORDER BY id)ids FROM batch_ids GROUP BY batch),projections AS MATERIALIZED(
 SELECT lajur.baca_uang_pemasok71('cash_projection',jsonb_build_object('company_id',p.company,'journal_ids',b.ids,'from',p.s,'cutoff',p.cutoff))v FROM batches b CROSS JOIN bounds p
),source_records AS MATERIALIZED(
 SELECT DISTINCT x FROM projections b CROSS JOIN LATERAL jsonb_array_elements(b.v->'items')x CROSS JOIN bounds p
 WHERE b.v->>'company_id'=p.company::text AND b.v->>'from'=p.s::text AND b.v->>'cutoff'=p.cutoff::text
),source_rows AS MATERIALIZED(
 SELECT x,(x->>'journal_id')::uuid journal,(x->>'cash_leg_id')::uuid leg FROM source_records WHERE x->>'state'='available'AND coalesce((x->>'anchor_only')::boolean,false)=false
),source_valid AS MATERIALIZED(
 SELECT r.* FROM source_rows r JOIN movements m ON m.id=r.journal CROSS JOIN bounds p WHERE(SELECT count(*)FROM source_records z WHERE(z.x->>'journal_id')::uuid=r.journal AND coalesce((z.x->>'anchor_only')::boolean,false)=false)=1
 AND r.x->>'company_id'=p.company::text AND r.x->>'journal_on'=m.tanggal::text AND r.x->>'source_module'='supplier71'AND r.x->>'source_kind'='batch_payment'
 AND r.x->>'historical_mode'='owner_version'AND r.x->>'allocation_coverage'='complete'AND r.x->>'cash_account'IN(SELECT kode FROM cash_codes)
 AND((r.x->>'cash_debit_minor')::numeric,(r.x->>'cash_credit_minor')::numeric)=(m.cash_d,m.cash_k)AND(m.cash_d=0)<>(m.cash_k=0)
 AND jsonb_array_length(r.x->'allocations')BETWEEN 1 AND 500
 AND(SELECT count(*)=count(DISTINCT a->>'allocation_id')AND sum((a->>'amount_minor')::numeric)=m.cash_d+m.cash_k AND bool_and((a->>'amount_minor')::numeric>0)FROM jsonb_array_elements(r.x->'allocations')a)
 AND((r.x->>'leg_kind'='normal'AND m.cash_d=0 AND r.x->'original_leg_id'='null'::jsonb AND r.x->'predecessor_event_id'='null'::jsonb
 AND NOT EXISTS(SELECT FROM jsonb_array_elements(r.x->'allocations')a WHERE a->'origin_allocation_id'IS DISTINCT FROM'null'::jsonb))
 OR(r.x->>'leg_kind'='reverse'AND m.cash_k=0 AND EXISTS(
 SELECT FROM source_records z JOIN cash_j old ON(old.id,old.tanggal)=((z.x->>'journal_id')::uuid,(z.x->>'journal_on')::date)
 WHERE z.x->>'state'='available'AND z.x->>'company_id'=p.company::text AND(z.x->>'cash_leg_id')::uuid=(r.x->>'original_leg_id')::uuid
 AND z.x->>'cash_leg_id'<>r.x->>'cash_leg_id'AND z.x->>'journal_id'<>r.x->>'journal_id'AND z.x->>'owner_document_id'=r.x->>'owner_document_id'
 AND z.x->>'owner_event_id'=r.x->>'predecessor_event_id'AND(z.x->>'owner_revision')::int<(r.x->>'owner_revision')::int AND z.x->>'owner_event_id'<>r.x->>'owner_event_id'
 AND(z.x->>'source_module',z.x->>'source_kind',z.x->>'cash_account')=(r.x->>'source_module',r.x->>'source_kind',r.x->>'cash_account')
 AND((z.x->>'cash_credit_minor')::numeric,(z.x->>'cash_debit_minor')::numeric)=(m.cash_d,m.cash_k)
 AND(old.cash_d,old.cash_k)=((z.x->>'cash_debit_minor')::numeric,(z.x->>'cash_credit_minor')::numeric)AND old.n>=2 AND old.d=old.k
 AND jsonb_array_length(z.x->'allocations')=jsonb_array_length(r.x->'allocations')
 AND NOT EXISTS(SELECT FROM jsonb_array_elements(r.x->'allocations')a WHERE NOT EXISTS(
 SELECT FROM jsonb_array_elements(z.x->'allocations')o WHERE a->>'origin_allocation_id'=o->>'allocation_id'AND a->>'allocation_id'<>o->>'allocation_id'
 AND(a-ARRAY['allocation_id','origin_allocation_id']::text[])=(o-ARRAY['allocation_id','origin_allocation_id']::text[])))
 )))
),classified AS MATERIALIZED(
 SELECT m.id,m.tanggal,m.number,'internal'::text category,'all_cash_legs'::text reason,m.cash_d debit,m.cash_k credit FROM movements m WHERE m.pure
 UNION ALL SELECT m.id,m.tanggal,m.number,l.category,'verified_source_cash_leg',m.cash_d,m.cash_k FROM movements m JOIN legacy_valid l ON l.journal=m.id
 UNION ALL SELECT m.id,m.tanggal,m.number,CASE WHEN(a->>'source_scope',a->>'economic_type',a->>'registry_kind')IN(('direct_goods','goods','stok'),('receipt_invoice','goods','penerimaan'))THEN'operating'
 WHEN(a->>'source_scope',a->>'economic_type',a->>'registry_kind')=('asset_purchase','fixed_asset','aset')THEN'investing'ELSE'unmapped'END,
 'historical_allocation',CASE WHEN m.cash_d>0 THEN(a->>'amount_minor')::numeric ELSE 0 END,CASE WHEN m.cash_k>0 THEN(a->>'amount_minor')::numeric ELSE 0 END
 FROM movements m JOIN source_valid r ON r.journal=m.id CROSS JOIN LATERAL jsonb_array_elements(r.x->'allocations')a
 UNION ALL SELECT m.id,m.tanggal,m.number,'unmapped','unproven_or_conflicting_source',m.cash_d,m.cash_k FROM movements m
 WHERE NOT m.pure AND NOT EXISTS(SELECT FROM legacy_valid l WHERE l.journal=m.id)AND NOT EXISTS(SELECT FROM source_valid r WHERE r.journal=m.id)
),cash_rows AS MATERIALIZED(
 SELECT id,tanggal,number,category,reason,sum(debit)debit,sum(credit)credit FROM classified GROUP BY id,tanggal,number,category,reason
),cash_groups AS(SELECT category,coalesce(sum(debit),0)debit,coalesce(sum(credit),0)credit FROM cash_rows GROUP BY category),
 balance_filtered AS(SELECT a.* FROM account_rows a,bounds p WHERE strpos(lower(a.code||' '||a.name),lower(p.q))>0),
 cash_filtered AS(SELECT a.* FROM cash_rows a,bounds p WHERE strpos(lower(a.number||' '||a.category),lower(p.q))>0),
 balance_page AS(SELECT *FROM balance_filtered ORDER BY code LIMIT(SELECT per_page FROM bounds)OFFSET(SELECT(page-1)::bigint*per_page FROM bounds)),
 cash_page AS(SELECT *FROM cash_filtered ORDER BY tanggal DESC,id,category,reason LIMIT(SELECT per_page FROM bounds)OFFSET(SELECT(page-1)::bigint*per_page FROM bounds)),
 summary AS(SELECT coalesce(sum(amount)FILTER(WHERE category='aset'),0)assets,coalesce(sum(amount)FILTER(WHERE category='liabilitas'),0)liabilities,
 coalesce(sum(amount)FILTER(WHERE category='ekuitas'),0)equity,coalesce(sum(amount)FILTER(WHERE category IN('pendapatan','beban')),0)result,
 coalesce(sum(debit),0)debit,coalesce(sum(credit),0)credit,coalesce(sum(line_count),0)line_count FROM account_rows),
 cash_summary AS(SELECT coalesce(sum(cash_d-cash_k)FILTER(WHERE tanggal<(SELECT s FROM bounds)),0)opening,coalesce(sum(cash_d-cash_k),0)closing FROM cash_j)
SELECT jsonb_build_object('company_id',p.company,'from',p.s,'requested_to',p.requested_end,'cutoff',p.cutoff,'server_business_day',p.today,'timezone','Asia/Jakarta','kind',p.kind,'q',p.q,'page',p.page,'per_page',p.per_page,
 'journal_count',(SELECT count(*)FROM j),'invalid_journal_count',(SELECT count(*)FROM cash_j WHERE n<2 OR d<>k),'cash_root_present',EXISTS(SELECT FROM cash_codes WHERE kode='1100'),
 'balance',jsonb_build_object('assets_minor',s.assets::text,'liabilities_minor',s.liabilities::text,'equity_accounts_minor',s.equity::text,'result_accounts_minor',s.result::text,
 'debit_minor',s.debit::text,'credit_minor',s.credit::text,'line_count',s.line_count,'total',(SELECT count(*)FROM balance_filtered),
 'rows',coalesce((SELECT jsonb_agg(jsonb_build_object('code',code,'name',name,'category',category,'active',active,'amount_minor',amount::text)ORDER BY code)FROM balance_page),'[]')),
 'cash',jsonb_build_object('opening_minor',c.opening::text,'closing_minor',c.closing::text,'observed_debit_minor',coalesce((SELECT sum(cash_d)FROM movements),0)::text,'observed_credit_minor',coalesce((SELECT sum(cash_k)FROM movements),0)::text,
 'groups',coalesce((SELECT jsonb_agg(jsonb_build_object('category',category,'debit_minor',debit::text,'credit_minor',credit::text)ORDER BY category)FROM cash_groups),'[]'),
 'total',(SELECT count(*)FROM cash_filtered),'unmapped_journals',(SELECT count(DISTINCT id)FROM cash_rows WHERE category='unmapped'),
 'rows',coalesce((SELECT jsonb_agg(jsonb_build_object('journal_id',id,'date',tanggal,'number',number,'category',category,'reason',reason,'debit_minor',debit::text,'credit_minor',credit::text)ORDER BY tanggal DESC,id,category,reason)FROM cash_page),'[]')),
 -- Freshness marker only, never source authentication. Posted rows immutable;
 -- a later append changes count/posted time. No full-history JSON payload.
 'snapshot_fingerprint',encode(sha256(convert_to(jsonb_build_array(p.company,p.s,p.cutoff,(SELECT count(*)FROM j),(SELECT max(diposting_pada)FROM j),s.debit,s.credit,
 (SELECT jsonb_agg(jsonb_build_array(code,name,category,active,normal,parent)ORDER BY code)FROM accounts),
 (SELECT jsonb_agg(jsonb_build_array(category,debit,credit)ORDER BY category)FROM cash_groups))::text,'UTF8')),'hex'))
FROM bounds p CROSS JOIN summary s CROSS JOIN cash_summary c
