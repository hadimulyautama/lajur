"""Targeted manual matching proof over all exact0001..0059 source on PG18.7.
Baseline catalogue failures remain a separate blocker, never replaced with new pins.
"""
from pg59_fixture import *
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier
from psycopg.types.json import Jsonb
from uuid import NAMESPACE_URL,uuid5
checks=[]
def uid(label):return uuid5(NAMESPACE_URL,'kas-bank-d7-qa/'+label)
def ok(value,label):
 if not value:raise AssertionError(label)
 checks.append(label)
def no(c,q,args,label):
 try:
  with c.transaction():c.execute(q,args)
 except psycopg.Error:checks.append(label);return
 raise AssertionError(label)
def snapshot(c):
 tables=['draf','audit_draf','jurnal','baris_jurnal','audit_posting','jurnal_manual','nomor_jurnal']
 result={}
 for name in tables:
  if c.execute('SELECT to_regclass(%s)',('lajur.'+name,)).fetchone()[0]:
   raw=c.execute(sql.SQL('SELECT COALESCE(jsonb_agg(v ORDER BY v::text),\'[]\')FROM(SELECT to_jsonb(t)v FROM lajur.{} t)s').format(sql.Identifier(name))).fetchone()[0]
   result[name]=hashlib.sha256(json.dumps(raw,sort_keys=True,default=str).encode()).hexdigest()
 seq=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall()
 result['sequences']=seq;return result
def main():
 if any(k.startswith('RAILWAY_')for k in os.environ):raise RuntimeError('No hosted config')
 draft=(Path(__file__).with_name('draft_rekonsiliasi.sql')).read_bytes();digest=hashlib.sha256(draft).hexdigest()
 with connect()as admin:
  exists=admin.execute("SELECT to_regclass('lajur.kas_bank_baris_bank')").fetchone()[0]
  marker=OUT/'draft-sha'
  if exists is None:
   with admin.transaction():admin.execute('SET LOCAL ROLE lajur_pilot_owner');admin.execute(draft.decode())
   marker.write_text(digest)
  elif not marker.exists()or marker.read_text()!=digest:raise RuntimeError('Existing candidate differs; reconcile before retry')
  if (OUT/'matching-result.json').exists():raise RuntimeError('Proof already completed; do not repeat setup')
  actors=dict((r[0],r[1:])for r in admin.execute('SELECT role_name,pengguna_id,perusahaan_id FROM lajur.prinsipal'))
  with connect('lajur_pilot_a')as a,connect('lajur_pilot_b')as b:
   for c in(a,b):
    if c.execute('SELECT count(*) FROM lajur.rekening').fetchone()==(0,):c.execute('SELECT lajur.siapkan_akun_awal()')
   # Idempotent canonical manual sources, not fabricated ledger rows.
   def journal(c,label,dr,cr,amount):
    p=dict(tanggal='2026-12-07',nomor='KB7-'+label,referensi=label,baris=[dict(akun=dr,deskripsi=label,debit=amount,kredit=0),dict(akun=cr,deskripsi=label,debit=0,kredit=amount)])
    c.execute("SELECT lajur.simpan_jurnal_manual35(%s,0,%s,'buat',%s)",(uid('root'+label),uid('request'+label),Jsonb(p)))
    return str(c.execute('SELECT jurnal_id FROM lajur.jurnal_manual WHERE akar_id=%s',(uid('root'+label),)).fetchone()[0])
   j1=journal(a,'A-in1000','1130','3100',100000);j2=journal(a,'A-in400','1130','3100',40000)
   jneg=journal(a,'A-out150','5600','1130',15000);transfer=journal(a,'A-transfer250','1110','1130',25000)
   jb=journal(b,'B-in1000','1130','3100',100000)
   ok(b.execute('SELECT count(*) FROM lajur.jurnal WHERE id=%s',(j1,)).fetchone()==(0,),'journal_tenant_fence')
   def rev(c,account='1130'):return c.execute('SELECT revisi FROM lajur.kas_bank_revisi WHERE akun=%s',(account,)).fetchone()[0]if c.execute('SELECT revisi FROM lajur.kas_bank_revisi WHERE akun=%s',(account,)).fetchone()else 0
   def manual(c,label,n,account='1130',key=None,r=None):
    p=dict(akun=account,tanggal='2026-12-07',jumlah_minor=n,referensi=label,deskripsi='Bukti sintetis '+label,konfirmasi_sumber='rekening_koran_bank')
    request_key=key or uid('bank'+label)
    old=admin.execute('SELECT hasil FROM lajur.kas_bank_permintaan WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.prinsipal WHERE role_name=%s)AND kunci=%s',(c.info.user,request_key)).fetchone()
    expected=(old[0]['revisi']-1 if old else rev(c,account))if r is None else r
    return c.execute('SELECT lajur.kas_bank_manual7(%s,%s,%s)',(request_key,expected,Jsonb(p))).fetchone()[0]
   s1=manual(a,'A-bank600',60000);s2=manual(a,'A-bank800',80000);sn=manual(a,'A-bank-out150',-15000);sb=manual(b,'B-bank1000',100000)
   ok(a.execute('SELECT count(*) FROM lajur.kas_bank_baris_bank').fetchone()==(3,)and b.execute('SELECT count(*) FROM lajur.kas_bank_baris_bank').fetchone()==(1,),'statement_force_rls_same_account_two_tenants')
   before=snapshot(admin)
   def pair(s,j,n,ordinal=1):return dict(baris_bank=s['id'],jurnal=j,urutan=ordinal,jumlah_minor=n)
   def payload(pairs):return dict(akun='1130',alokasi=pairs,catatan='Dipilih manusia dari bukti sintetis')
   def match(c,label,pairs,r=None,key=None):
    request_key=key or uid('match'+label)
    old=admin.execute('SELECT hasil FROM lajur.kas_bank_permintaan WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.prinsipal WHERE role_name=%s)AND kunci=%s',(c.info.user,request_key)).fetchone()
    expected=(old[0]['revisi']-1 if old else rev(c))if r is None else r
    return c.execute('SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(request_key,expected,Jsonb(payload(pairs)))).fetchone()[0]
   def cancel(c,label,g,r=None,key=None):return c.execute('SELECT lajur.kas_bank_batal7(%s,%s,%s)',(key or uid('cancel'+label),rev(c)if r is None else r,Jsonb(dict(akun='1130',cocok_id=g['id'],alasan='Koreksi pasangan sintetis')))).fetchone()[0]
   def amount(c,s=None,j=None,ordinal=1):
    q="SELECT COALESCE(sum(x.jumlah_minor),0)FROM lajur.kas_bank_alokasi x WHERE "+('x.baris_bank_id=%s'if s else'(x.jurnal_id,x.urutan)=(%s,%s)')+" AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal'))"
    return int(c.execute(q,(s['id'],)if s else(j,ordinal)).fetchone()[0])
   g1=match(a,'partial',[pair(s1,j1,20000)]);ok(amount(a,s=s1)==20000 and amount(a,j=j1)==20000,'partial_amount_from_evidence')
   p=payload([pair(s1,j1,40001)])
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('over'),rev(a),Jsonb(p)),'statement_overallocation_rejected_atomic')
   g2=match(a,'manybank-onejournal',[pair(s2,j1,80000)]);ok(amount(a,j=j1)==100000,'many_bank_to_one_journal_exact')
   # Two writers compete over the same remaining bank amount/revision.
   race_revision=rev(a);barrier=Barrier(2)
   def contender(label):
    with connect('lajur_pilot_a')as c:
     barrier.wait()
     try:return ('ok',match(c,label,[pair(s1,j2,40000)],r=race_revision))
     except psycopg.Error:return('conflict',None)
   with ThreadPoolExecutor(2)as pool:results=list(pool.map(contender,['raceA','raceB']))
   ok(sorted(r[0]for r in results)==['conflict','ok']and amount(a,s=s1)==60000 and amount(a,j=j2)==40000,'race_one_winner_no_overallocation')
   g3=next(v for state,v in results if state=='ok')
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('foreignbank'),rev(a),Jsonb(payload([pair(sb,j1,1)]))),'foreign_statement_rejected')
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('foreignjournal'),rev(a),Jsonb(payload([pair(s1,jb,1)]))),'foreign_journal_rejected')
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('wrongdirection'),rev(a),Jsonb(payload([pair(sn,j1,1)]))),'opposite_direction_rejected')
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('wrongordinal'),rev(a),Jsonb(payload([pair(sn,jneg,1,1)]))),'wrong_journal_account_ordinal_rejected')
   gn=match(a,'negative',[pair(sn,jneg,15000,2)]);ok(amount(a,s=sn)==15000,'negative_signed_endpoint_exact')
   oldr=g2['revisi']-1;cancel(a,'unmatch',g2)
   ok(amount(a,s=s2)==0 and amount(a,j=j1)==20000,'unmatch_releases_amount_keeps_history')
   ok(match(a,'manybank-onejournal',[pair(s2,j1,80000)],r=oldr)==g2 and amount(a,s=s2)==0,'replay_after_cancel_does_not_reactivate')
   g4=match(a,'rematch',[pair(s2,j1,80000)]);ok(g4['id']!=g2['id'],'rematch_new_versioned_group')
   # Changed payload and explicit stale context both reject.
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('matchpartial'),0,Jsonb(payload([pair(s1,j1,3)]))),'same_key_different_payload_conflict')
   no(a,'SELECT lajur.kas_bank_cocok7(%s,%s,%s)',(uid('stale'),0,Jsonb(payload([pair(s1,j1,1)]))),'stale_revision_rejected')
   # Successful receipt remains replayable in a now-locked financial period.
   tenant=actors['lajur_pilot_a'][1];admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(tenant,))
   ok(match(a,'partial',[pair(s1,j1,20000)],r=0 if False else g1['revisi']-1)==g1,'receipt_replay_precedes_period_lock')
   no(a,'SELECT lajur.kas_bank_batal7(%s,%s,%s)',(uid('lockedcancel'),rev(a),Jsonb(dict(akun='1130',cocok_id=g4['id'],alasan='Coba terkunci'))),'locked_unmatch_rejected')
   try:manual(a,'locked',100)
   except psycopg.Error:checks.append('locked_manual_statement_rejected')
   else:raise AssertionError('locked manual accepted')
   admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(tenant,))
   ok(snapshot(admin)==before,'all_canonical_ledger_audit_and_sequences_unchanged_by_reconciliation')
   # Exact-key concurrent retry creates only one new evidence row.
   r=rev(a);barrier=Barrier(2)
   def duplicate(_):
    with connect('lajur_pilot_a')as c:barrier.wait();return manual(c,'retryrace',10,r=r)
   with ThreadPoolExecutor(2)as pool:dupes=list(pool.map(duplicate,[1,2]))
   ok(dupes[0]==dupes[1]and a.execute('SELECT count(*) FROM lajur.kas_bank_baris_bank WHERE id=%s',(dupes[0]['id'],)).fetchone()==(1,),'concurrent_retry_same_receipt_exactly_once')
   no(a,'UPDATE lajur.kas_bank_alokasi SET jumlah_minor=1',(),'direct_runtime_dml_denied')
   no(a,'SELECT lajur._kas_bank_selesai7(%s,%s,%s,%s,%s)',(uid('private'),'1130','manual',Jsonb({}),Jsonb({})),'private_helper_execute_denied')
   for role in('lajur_pilot_identity','lajur_automation_executor'):
    ok(admin.execute("SELECT has_function_privilege(%s,'lajur.kas_bank_cocok7(uuid,integer,jsonb)','EXECUTE')",(role,)).fetchone()==(False,),role+'_cannot_match')
   # Metadata guards must include parent subtrees, disabled descendants and statement-only usage.
   no(a,"SELECT lajur.ubah_rekening('1130','Bank','aset','debit','1500',true)",(),'used_leaf_reparent_denied')
   no(a,"SELECT lajur.ubah_rekening('1100','Kas Bank','aset','debit','1500',true)",(),'used_parent_subtree_reparent_denied')
   a.execute("SELECT lajur.buat_rekening('1191','Bukti saja','aset','debit','1100')")
   es=manual(a,'evidence-only',50,account='1191')
   no(a,"SELECT lajur.ubah_rekening('1191','Bukti saja','beban','debit',null,true)",(),'evidence_only_category_reparent_denied')
   no(a,"SELECT lajur.ubah_rekening('1191','Bukti saja','aset','kredit','1100',true)",(),'evidence_only_normal_change_denied')
   no(a,"SELECT lajur.buat_rekening('1192','Child','aset','debit','1191')",(),'evidence_account_cannot_be_parent')
   a.execute("SELECT lajur.ubah_rekening('1130','Bank arsip','aset','debit','1100',false)")
   cancel(a,'inactive',g4);ok(amount(a,s=s2)==0,'unmatch_on_inactive_account_allowed')
   a.execute("SELECT lajur.ubah_rekening('1130','Bank','aset','debit','1100',true)")
   admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s",(tenant,))
   no(a,'SELECT lajur.kas_bank_manual7(%s,0,%s)',(uid('revoked'),Jsonb(dict(akun='1130',tanggal='2026-12-07',jumlah_minor=10,referensi='R',deskripsi='',konfirmasi_sumber='rekening_koran_bank'))),'revoked_admin_cannot_write')
   admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s",(tenant,))
   result=dict(status='PASS_TARGETED_ENGINE_WITH_BASELINE_CATALOGUE_BLOCKER',postgres='18.7',schema_sources='0001..0059',checks=checks,count=len(checks),sql_sha256=digest,baseline_catalogue='FAIL separate receipt preserved',financial_post_by_engine=False)
   (OUT/'matching-result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],checks=len(checks))))
if __name__=='__main__':main()
