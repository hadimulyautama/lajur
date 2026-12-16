"""Read-only period batching delta on the existing owned socket factory."""
import hashlib,json,os,re,time,secrets
from datetime import timedelta
from pathlib import Path
from uuid import uuid4
from contextlib import ExitStack
from unittest.mock import patch
def emit(kind,value):print('PERF119_'+kind+'='+json.dumps(value,sort_keys=True,default=str),flush=True)
def run(ctx):
 from app import biaya_dimuka as prepaid,biaya_dimuka_web as page,startup76,migration_ownership_core as core
 setup=ctx['setup'];role=ctx['role'];company=ctx['company']
 days=[ctx['start']+timedelta(days=31*i)for i in range(121)]
 for principal in(role,'lajur_pilot_b'):
  with ctx['connect'](principal)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   original={day:c.execute('SELECT lajur.periode_jurnal_manual35(%s)',(day,)).fetchone()[0]for day in days}
   batch=dict(c.execute(page._PERIODS_SQL,(days,)).fetchall())
   assert batch==original and len(batch)==121
   c.execute('ROLLBACK')
  emit('PERIOD_BATCH',dict(principal=principal,distinct_dates=121,scalar_queries=121,batch_queries=1,parity=True,positive_dates=sum(v is True for v in batch.values())))
 with ctx['connect'](role)as c:day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
 root=uuid4()
 with ctx['connect'](role)as c:
  c.autocommit=False
  prepaid.store(c,root,dict(permintaan=str(uuid4()),revisi='0',tanggal=day.isoformat(),mulai=(day+timedelta(days=1)).isoformat(),jumlah_bulan='12',nilai='0.12',akun_aset='1420',akun_beban='5600',rekening_bayar='1110',referensi='Owned period-read delta',basis_pengakuan='[]',basis_penugasan=''),'buat')
  c.commit()
 token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(40)
 digest=lambda value:hashlib.sha256(value.encode()).hexdigest()
 with ctx['connect'](role)as c:actor=c.execute('SELECT pengguna_id FROM lajur.konteks()').fetchone()[0]
 with setup.admin()as c:
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'1 hour')",(digest(token),actor,company,digest(csrf)))
  before=startup76.facts(core,c,time.monotonic()+90)
 # HTTP enters the real FastAPI routes and read guards. Only the factory's
 # existing principal connection seam is used; no role/grant/policy changes.
 all_text='\n'.join(p.read_text()for p in Path('/qa108/src/rebuild/app').glob('*.py'))
 for flag in set(re.findall(r"['\"](LAJUR_[A-Z0-9_]+)['\"]",all_text)):
  if flag.endswith(('_ENABLED','_POSTING')):os.environ[flag]='0'if any(x in flag for x in('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1'
 from app import db,web,identity_pool118,main
 from starlette.testclient import TestClient
 import native_pages
 counts=[]
 class Connection(native_pages.Connection):
  def execute(self,q,p=None,**kw):
   if q==page._PERIODS_SQL:counts.append(len(p[0]))
   return super().execute(q,p,**kw)
 def connect(principal):
  c=ctx['connect'](principal);c.autocommit=False
  return Connection(c)
 headers={'cookie':'lajur_session='+token+'; lajur_csrf='+csrf,'x-lajur-company':str(company)}
 with ExitStack()as stack:
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
  stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-period119-identity'))
  stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',b'owned-only-not-a-production-key00')))
  client=TestClient(main.app,base_url='https://fixture.invalid',follow_redirects=False)
  try:
   for suffix in('','/ubah','/hapus'):
    counts.clear();response=client.get('/biaya-dibayar-di-muka/'+str(root)+suffix,headers=headers)
    assert response.status_code==200 and'Data belum dapat ditampilkan.'not in response.text
    assert counts==[1],(suffix,counts)
    emit('PERIOD_HTTP',dict(suffix=suffix or'detail',status=200,period_queries=len(counts),days=counts[0],native_fallback=True,frontend_browser_tested=False))
  finally:client.close();identity_pool118.close_idle()
 with setup.admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 emit('PERIOD_RESULT',dict(status='VERIFIED_OWNED_PERIOD_BATCH_AND_HTTP',canonical_facts_unchanged_after_reads=True,full_ci=False,beta_changed=False,tls_tested=False))
