"""Read-only oracle after official-browser one-journal/two-bank confirmation."""
from candidate_app import socket,strict_ready
from readiness_rehearsal import OUT,snap,setup
from app import rekonsiliasi_bank as reader
import json

def main():
 if(OUT/'candidate-browser-result.json').exists():raise RuntimeError('Readback exists; do not silently replace it')
 case=json.loads((OUT/'browser-case.json').read_text());before=json.loads((OUT/'candidate-browser-before.private.json').read_text());strict_ready()
 with socket('postgres')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);after=snap(c,148)
  for k,v in before['tables'].items():
   if not k.startswith('kas_bank_'):assert after['tables'][k]==v,k
  for k in ('sequences','ledger','journal_balances','cost_pools','global_roles','registry'):assert json.loads(json.dumps(after[k],default=str))==before[k],k
  paired=c.execute('SELECT x.cocok_id,x.baris_bank_id,x.jurnal_id,x.urutan,x.akun,s.akun,s.jumlah_minor,s.mata_uang,x.jumlah_minor FROM lajur.kas_bank_alokasi x JOIN lajur.kas_bank_baris_bank s ON(s.perusahaan_id,s.id)=(x.perusahaan_id,x.baris_bank_id)WHERE x.jurnal_id=%s AND x.urutan=%s',(case['journal'],case['ordinal'])).fetchall()
  assert len(paired)==2 and len({r[0]for r in paired})==1 and len({r[2]for r in paired})==1
  assert {str(r[1])for r in paired}=={r['id']for r in case['rows']if r['minor']>0}
  assert all(r[4]==r[5]==case['account']and r[6]>0 and r[7]=='IDR'and r[8]==r[6]for r in paired)
  assert sum(r[8]for r in paired)==case['journal_minor']
 with socket('lajur_pilot_a')as a:
  a.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');bank=reader.read(a,case['account'],size=100)['rows'];journal=reader.read(a,case['account'],side='jurnal',size=100)['rows'];hist=reader.history(a,case['account'])
  selected=[r for r in bank if str(r['id'])in{v['id']for v in case['rows']}];fee=next(r for r in selected if r['jumlah_minor']<0)
  assert len(selected)==3 and fee['status']=='belum_cocok'and fee['teralokasi']==0 and fee['sisa']==500
  assert all(r['status']=='cocok'and r['sisa']==0 for r in selected if r['jumlah_minor']>0)
  j=next(r for r in journal if str(r['id'])==case['journal']and r['urutan']==case['ordinal']);assert j['status']=='cocok'and j['teralokasi']==case['journal_minor']and j['sisa']==0
  assert len(hist[0]['pasangan'])==2
 report=dict(status='PASS_BROWSER_ONE_JOURNAL_TWO_BANK_NO_AUTO_FEE',existing_journal=case['journal'],journal_ordinal=case['ordinal'],account=case['account'],currency='IDR',direction='masuk',journal_minor=case['journal_minor'],bank_parts_minor=case['parts'],match_groups=1,allocations=2,bank_states=['cocok','cocok'],journal_state='cocok',fee_minor=fee['jumlah_minor'],fee_state=fee['status'],fee_allocated_minor=0,auto_adjustment_journals=0,old142_tables_4sequences_unchanged=True,browser=dict(desktop=1366,mobile=390,no_document_overflow=True,source_journal_link_and_back=True,audit_two_links_same_journal=True,screenshots_inline=True),full_ci=False,hosted=False)
 (OUT/'candidate-browser-result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
