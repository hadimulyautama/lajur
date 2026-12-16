"""Correct physical-plan evidence only. Product source and passed math unchanged."""
import json
PREVIOUS_SQL="\nWITH codes AS(SELECT unnest(%(codes)s::text[]) AS code),\npicked AS MATERIALIZED(\n SELECT x.* FROM codes c CROSS JOIN LATERAL(\n  SELECT b.akun,j.perusahaan_id,j.id,j.tanggal,j.diposting_pada,b.urutan,b.debit,b.kredit,j.keterangan\n  FROM lajur.jurnal j JOIN lajur.baris_jurnal b\n   ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)\n  WHERE j.tanggal BETWEEN %(start)s AND %(end)s AND b.akun=c.code\n  ORDER BY j.tanggal,j.diposting_pada,j.id,b.urutan\n  LIMIT %(limit)s OFFSET CASE WHEN c.code=%(detail)s THEN %(offset)s ELSE 0 END\n )x\n),boundary AS(\n SELECT DISTINCT ON(akun) akun,tanggal,diposting_pada,id,urutan\n FROM picked ORDER BY akun,tanggal,diposting_pada,id,urutan\n),controls AS(\n SELECT b.akun,count(*) AS total_rows,\n  count(*) FILTER(WHERE(j.tanggal,j.diposting_pada,j.id,b.urutan)<(p.tanggal,p.diposting_pada,p.id,p.urutan)) AS prior_rows,\n  COALESCE(sum(b.debit::numeric-b.kredit::numeric)\n   FILTER(WHERE(j.tanggal,j.diposting_pada,j.id,b.urutan)<(p.tanggal,p.diposting_pada,p.id,p.urutan)),0) AS prior_delta\n FROM lajur.jurnal j JOIN lajur.baris_jurnal b\n  ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)\n JOIN boundary p ON p.akun=b.akun\n WHERE j.tanggal BETWEEN %(start)s AND %(end)s\n GROUP BY b.akun\n)\nSELECT p.akun,p.id,p.tanggal,p.diposting_pada,p.urutan,p.debit,p.kredit,\n COALESCE(NULLIF(m.baris->(p.urutan-1)->>'deskripsi',''),\n          NULLIF(prev.baris->(p.urutan-1)->>'deskripsi',''),p.keterangan) AS deskripsi,\n t.prior_rows+row_number() OVER w AS nomor_baris,\n t.prior_delta+sum(p.debit::numeric-p.kredit::numeric)\n  OVER(w ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS mutasi_berjalan,\n t.total_rows AS jumlah_baris\nFROM picked p JOIN controls t ON t.akun=p.akun\nLEFT JOIN lajur.jurnal_manual m ON(m.perusahaan_id,m.jurnal_id)=(p.perusahaan_id,p.id)\nLEFT JOIN lajur.jurnal_manual rev ON(rev.perusahaan_id,rev.pembalik_id)=(p.perusahaan_id,p.id)\nLEFT JOIN lajur.jurnal_manual prev ON(prev.perusahaan_id,prev.id)=(rev.perusahaan_id,rev.asal_id)\nWINDOW w AS(PARTITION BY p.akun ORDER BY p.tanggal,p.diposting_pada,p.id,p.urutan)\nORDER BY p.akun,nomor_baris\n"
def walk(plan):
 yield plan
 for child in plan.get('Plans',[]):yield from walk(child)
def run(ctx):
 from app import buku_besar as d
 with ctx['connect']('lajur_pilot_a')as c:
  c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
  total=c.execute("SELECT count(*)FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE j.tanggal BETWEEN %s AND %s AND b.akun='1110'",(ctx['start'],ctx['end'])).fetchone()[0]
  args=dict(start=ctx['start'],end=ctx['end'],codes=['1110'],detail='1110',offset=0,limit=20,total_lines=total)
  plans={name:c.execute('EXPLAIN(ANALYZE,BUFFERS,FORMAT JSON,TIMING OFF)'+query,args).fetchone()[0]for name,query in(('previous',PREVIOUS_SQL),('candidate',d.DETAIL_SQL))}
  aggregates=[n for n in walk(plans['candidate'][0]['Plan'])if n.get('Node Type')=='Aggregate']
  reads=[n for agg in aggregates for n in walk(agg)if n.get('Relation Name')in('jurnal','baris_jurnal')and n.get('Actual Loops',0)>0]
  print('PERF119_PLAN126_OBSERVED='+json.dumps(dict(plans=plans,prefix_history_read_nodes=reads,aggregate_execution=[dict(loops=n.get('Actual Loops'),rows=n.get('Actual Rows'))for n in aggregates]),sort_keys=True),flush=True)
  assert not reads,'First-page prefix still read journal history'
  c.execute('ROLLBACK')
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED126_PHYSICAL_PLAN_ONLY',no_product_change=True,reused_math_run=49823565512,reused_large_parity_and_rr_assertions_run=49824779095,beta_changed=False,full_ci=False)),flush=True)
