"""One root-authorized synthetic master append through public buat_rekening.
No retry, owner, privilege/policy change, or financial transaction posting.
"""
import json,hashlib
from pathlib import Path
from http_fixture_client import Client,ROOT
from native_client import literal
OUT=ROOT/'docs/qa/paket-pemasok-lot71/GRNI71-MASTER-SEED.json'
if OUT.exists():raise RuntimeError('Read existing receipt; never repeat the master call')
c=Client();assert c.manifest['database']=='lajur_supplier71_http_bcf0c53f266d'and c.identity['module']=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
s=dict(status='STARTED_GENUINE_PUBLIC_MASTER_ONLY',database=c.manifest['database'],module=c.identity['module'],identity=c.identity,intent=None,financial_writes=0,public_master_calls=0)
def save():
 tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(s,indent=2,default=str)+'\n');tmp.replace(OUT)
def read(q):return c.metadata_batch([('value',q)])['value']
def account():return read("SELECT to_jsonb(z)FROM(SELECT perusahaan_id,kode,nama,kategori,saldo_normal,induk_kode,aktif FROM lajur.rekening WHERE kode='2199')z")
def choice():
 p=dict(company_id=c.identity['company'],id=None,order_id=None,q='2199',page=1,per_page=20,kind='grni_account',selected='2199')
 return read('SELECT lajur.baca_penerimaan_barang68(\'choices\','+literal(json.dumps(p))+'::jsonb)')
def financial():return read("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')::text)FROM lajur.jurnal z),'line_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.baris_jurnal z),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.peristiwa_stok z),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.aset_register z))")
save()
try:
 s['before']=financial();assert s['before']['journals']==99
 s['account_before']=account();assert s['account_before']is None,'Account2199 already exists; stop without overwrite'
 can_audit=read("SELECT has_table_privilege(current_user,'lajur.audit_rekening','SELECT')")
 s['audit_direct_select_already_granted']=can_audit
 definition=read("SELECT pg_get_functiondef('lajur.buat_rekening(text,text,text,text,text)'::regprocedure)")
 assert 'INSERT INTO lajur.audit_rekening'in definition
 s['official_writer_definition_sha256']=hashlib.sha256(definition.encode()).hexdigest();save()
 s['intent']=dict(function='lajur.buat_rekening(text,text,text,text,text)',arguments=['2199','Barang diterima belum ditagih QA71','liabilitas','kredit',None],state='SAVED_BEFORE_ONE_PUBLIC_CALL');save()
 try:
  ack=c.sql("SELECT to_jsonb(lajur.buat_rekening('2199','Barang diterima belum ditagih QA71','liabilitas','kredit',NULL::text));")
 except Exception as e:
  s['intent'].update(state='STOP_UNKNOWN_OR_REJECTED_NO_RETRY',error=str(e)[:2000]);save()
  try:s['account_after_error']=account();s['public_choice_after_error']=choice();s['financial_after_error']=financial()
  except Exception as e2:s['readback_error']=str(e2)[:1500]
  save();raise
 s['public_master_calls']=1;s['intent'].update(state='ACK_OBSERVED',ack=ack);save();assert ack=='2199'
 a=account();s['account_after']=a;s['choice_after']=choice();s['after']=financial();save()
 assert a==dict(perusahaan_id=c.identity['company'],kode='2199',nama='Barang diterima belum ditagih QA71',kategori='liabilitas',saldo_normal='kredit',induk_kode=None,aktif=True)
 choices=s['choice_after']['items']+([s['choice_after']['selected_extra']]if s['choice_after'].get('selected_extra')else[])
 assert any(x['value']=='2199'for x in choices)and s['after']==s['before']
 if can_audit:
  s['audit_rows']=read("SELECT coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')FROM lajur.audit_rekening z WHERE kode='2199'")
  assert len(s['audit_rows'])==1 and s['audit_rows'][0]['perusahaan_id']==c.identity['company']and s['audit_rows'][0]['pengguna_id']==c.identity['actor']and s['audit_rows'][0]['tindakan']=='buat'
 else:s['audit_limit']='Audit row not directly readable by app role. Official pinned writer inserts audit atomically; identity/context+definition verified; no claim of direct audit-row read.'
 s['intent']['state']='ACK_AND_PUBLIC_READBACK_CONFIRMED';s['status']='PASS_ONE_SYNTHETIC_GRNI_MASTER_NO_FINANCIAL_DELTA';save();print(json.dumps(dict(status=s['status'],account='2199',journals=99,audit_row_read=can_audit)))
except Exception as e:
 s.update(status='STOP_GRNI_MASTER_RECONCILE_NO_RETRY',error_type=type(e).__name__,error=str(e)[:2300]);save();print(json.dumps(dict(status=s['status'],error=s['error'])));raise
