"""One private closing projection joins the existing ledger to canonical inputs.
No independent balance/depreciation calculator or observed heartbeat is used.
The old source remains pinned for reuse of unchanged baseline17 evidence.
"""
from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parents[2]
OLD='6901426a0bfcd6a95c358a1b88c57f25f942dedcb5941c7b7cef9841a96621ec'
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Canonical closing source differs: '+a[:80])
 return s.replace(a,b,1)
def query():
 s=(ROOT/'backend/src/persistence/dao/closing_preview.sql').read_text()
 if hashlib.sha256(s.encode()).hexdigest()!=OLD:raise ValueError('Exact existing ledger/range projection required')
 s=once(s,'), due AS MATERIALIZED(SELECT * FROM occurrences WHERE book_date BETWEEN s AND cutoff AND(ends IS NULL OR book_date<=ends)),',
 "), due AS MATERIALIZED(SELECT * FROM occurrences WHERE book_date BETWEEN s AND cutoff AND(ends IS NULL OR book_date<=ends)AND(module<>'aset62'OR lajur._aset_susut_lama_berlaku(perusahaan_id,document_id,book_date)IS TRUE)),")
 start=s.index(' due_page AS(');end=s.index('\nSELECT jsonb_build_object(',start)
 normalized=""" adjustment_due AS MATERIALIZED(
 SELECT o.* FROM bounds p CROSS JOIN LATERAL lajur._kewajiban_susut_penyesuaian(p.company,p.s,p.e,p.today)o
 ), source_due AS MATERIALIZED(
 SELECT x,u.urutan FROM bounds p CROSS JOIN LATERAL lajur._kewajiban_sumber_perbaikan(p.company,p.s,p.e,p.today)x
 JOIN lajur.alokasi_perbaikan_pembelian src ON(src.perusahaan_id,src.id)=(p.company,(x->'source_identity'->>'allocation_id')::uuid)
 JOIN lajur.unit_penerimaan_pembelian65 u ON(u.perusahaan_id,u.dokumen_id,u.revisi,u.id)=(p.company,src.dokumen_id,src.revisi_penerimaan,src.baris_penerimaan)
 WHERE x->'requires_review'='true'::jsonb
 ), all_pending AS MATERIALIZED(
 SELECT d.module,d.document_id,d.version,d.ordinal,d.book_date,d.document_id sort_id,
 jsonb_build_object('company_id',d.perusahaan_id,'module',d.module,'document_id',d.document_id,'version',d.version,'ordinal',d.ordinal,'book_date',d.book_date,'label',d.label,'last_kind',d.last_kind,'reason',coalesce(d.reason,''),'journal_id',d.journal_id,
 'journal_valid',EXISTS(SELECT FROM j JOIN journal_sums v ON v.id=j.id WHERE j.id=d.journal_id AND j.perusahaan_id=d.perusahaan_id AND j.tanggal=d.book_date AND v.d=v.c AND v.d>0 AND(d.module='biaya58'OR v.d=d.amount)),
 'amount_minor',d.amount::text,'expected_minor',d.expected_amount::text,'attempted_at',d.attempted_at)data FROM pending d
 UNION ALL
 SELECT 'aset_penyesuaian',d.document_id,d.version,d.ordinal,d.book_date,d.version_id,
 jsonb_build_object('company_id',d.company_id,'module','aset_penyesuaian','document_id',d.document_id,'version',d.version,'ordinal',d.ordinal,'book_date',d.book_date,'label',d.label,'last_kind',d.last_kind,'reason',coalesce(d.reason,''),'journal_id',d.journal_id,'journal_valid',d.journal_valid,'amount_minor',d.amount_minor,'expected_minor',d.expected_minor,'attempted_at',d.attempted_at)
 FROM adjustment_due d WHERE NOT d.journal_valid
 UNION ALL
 SELECT 'sumber_perbaikan',(x->'source_identity'->>'document_id')::uuid,(x->'source_identity'->>'revision')::integer,urutan,(x->>'date')::date,(x->'source_identity'->>'allocation_id')::uuid,
 jsonb_build_object('company_id',x->'company','module','sumber_perbaikan','document_id',x->'source_identity'->'document_id','version',x->'source_identity'->'revision','ordinal',urutan,
 'book_date',x->>'date','label','Sumber perbaikan Pembelian · '||(x->'source_identity'->>'document_id'),'last_kind','perlu_tinjau',
 'reason',CASE WHEN x->'financial_valid'IS DISTINCT FROM'true'::jsonb THEN'Bukti keuangan sumber tidak lengkap'
 WHEN x->'active'='false'::jsonb THEN'Sumber tidak aktif tetapi masih mempunyai klaim'
 WHEN(x->>'used_minor')::numeric>(x->>'ceiling_minor')::numeric THEN'Klaim melampaui basis modal sumber'
 ELSE'Sumber siap atau telah dikapitalisasi belum seluruhnya diadopsi ke buku aset'END,
 'journal_id',x->'journal','journal_valid',false,'amount_minor',x->>'pending_minor','expected_minor',x->>'ceiling_minor','attempted_at',NULL)
 FROM source_due
 ), due_page AS(SELECT *FROM all_pending ORDER BY book_date,module,document_id,version,ordinal,sort_id
 LIMIT(SELECT per_page FROM bounds)OFFSET(SELECT(page-1)::bigint*per_page FROM bounds))"""
 s=s[:start]+normalized+s[end:]
 s=once(s,"'total_outstanding',(SELECT count(*)FROM pending)","'total_outstanding',(SELECT count(*)FROM all_pending)")
 start=s.index(" 'outstanding',");end=s.index(" 'snapshot_fingerprint',",start)
 s=s[:start]+" 'outstanding',coalesce((SELECT jsonb_agg(data ORDER BY book_date,module,document_id,version,ordinal,sort_id)FROM due_page),'[]'::jsonb),\n"+s[end:]
 old="(SELECT jsonb_agg(jsonb_build_array(module,document_id,version,ordinal,book_date,last_kind,attempted_at,correction_id,correction_journal_id)ORDER BY module,document_id,ordinal)FROM evidence)"
 s=once(s,old,old+",(SELECT jsonb_agg(data ORDER BY book_date,module,document_id,version,ordinal,sort_id)FROM all_pending)")
 return s

def compose():
 s=query();head='WITH p AS ('
 if s.count(head)!=1 or s.count('), bounds AS(')!=1:raise ValueError('One canonical bound required')
 s="WITH p AS(SELECT p_company company,p_start s,p_end e,p_today today,1::int page,1::int account_page,20::int per_page), bounds AS("+s.split('), bounds AS(',1)[1]
 # The period-control writer/curated preview share this one range kernel. Reader
 # RPC/HTTP promotion is separate; no host route or raw function grant here.
 return """-- PRIVATE successor kernel; baseline ledger expressions remain unchanged.
CREATE OR REPLACE FUNCTION lajur._snapshot_kontrol_periode(p_company uuid,p_start date,p_end date,p_today date)RETURNS jsonb
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $close108$
"""+s+"\n$close108$;\n"
