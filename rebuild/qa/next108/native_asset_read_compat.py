"""UNEXECUTED native callback for the EXISTING approved schema75 fixture.

No entry point, network, clock, bootstrap/role grant, registry activation or
workflow change here. Integrator must attach this ONCE to the official factory
only when its runtime/approval is available. Uses existing public62 functions.
This proves the READ adapter, NOT Rust HTTP or final production startup.
"""
from copy import deepcopy
from uuid import uuid4
import os,re

def run(ctx):
 if os.environ.get('LAJUR_NATIVE_SCOPE')!='OWNED_ACTIONS_SOCKET_ONLY' or not os.environ.get('GITHUB_RUN_ID','').isdigit() or not re.fullmatch('[0-9a-f]{40}',os.environ.get('CANDIDATE_SHA','')) or any(k.startswith('RAILWAY_')for k in os.environ):
  raise RuntimeError('Only the existing owned Actions socket-only fixture may execute this callback')
 if ctx.get('reference',{}).get('base_sha')!='1308f6f714f8dc7afa482610ac80d4ef99113ece' or ctx.get('catalogue_sha256')!='07b14090b4fabbbf90bcc29494e668eb41d743456195dbbf2b8ecfa864015c56':
  raise RuntimeError('Exact independently compiled fixture reference required')
 from psycopg.types.json import Jsonb
 from app import aset_projection110 as projection
 import native_startup75 as setup
 read,write,purchase,check,ledger,connect=(ctx[n]for n in ['read','write','purchase','check','ledger','connect'])
 role,company,today=(ctx[n]for n in ['role','company','today'])
 if read(role,"SELECT current_setting('listen_addresses'),inet_server_addr()")!=('',None):raise RuntimeError('Non-socket-only database rejected before any write')
 original=purchase(60_000_000)
 with setup.admin()as c:
  parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,original['doc'],original['unit'])).fetchone()
 row=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
 write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,row[0],uuid4(),Jsonb(dict(nomor=row[1],nama=row[2],kategori=row[3],catatan=row[4],mode='tanpa'))))
 revision=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
 write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,revision,uuid4(),Jsonb(dict(tanggal=str(today)))))
 source=purchase(10_000_000,parent)
 with setup.admin()as c:journal=c.execute('SELECT jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,source['doc'])).fetchone()[0]
 base=dict(id=parent,acquisition_id=acquisition,mode='tanpa',capitalized=True,disposed_return=None,recognized_amount=60_000_000,depreciated_amount=0,book_value=60_000_000,book_verified=True)
 def projected(who,item):
  with connect(who)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   try:projection.project(c,[item])
   finally:c.execute('ROLLBACK')
 before=ledger();pending=deepcopy(base);projected(role,pending)
 check('canonical read adapter withholds old verified balance for a pending source',pending['book_value']is None and pending['recognized_amount']is None and pending['pending_adjustment_source_count']==1 and ledger()==before)
 data=dict(versi='0',jenis='renovasi',efektif=str(today),alasan='Adopsi uji pembaca kanonis',referensi='Sumber '+str(journal),komponen='',sumber=str(journal)+':1',jumlah='100000.00',umur='',residu='',mulai='')
 preview=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
 write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=preview['fingerprint']))))
 before=ledger();item=deepcopy(base);projected(role,item)
 with setup.admin()as c:asset_gl=c.execute("SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal WHERE perusahaan_id=%s AND akun='1500'",(company,)).fetchone()[0]
 check('canonical read adapter reconciles adopted renovation to the same asset control',item['book_verified']is True and item['recognized_amount']==70_000_000 and item['book_value']==70_000_000 and item['adjustment_revision']==1 and asset_gl==70_000_000 and ledger()==before)
 foreign=deepcopy(base)
 try:projected('lajur_pilot_b',foreign)
 except projection.ProjectionUnavailable:pass
 else:raise AssertionError('Foreign register page reached canonical balances')
 check('canonical read adapter rejects a foreign page without mutation or disclosure',foreign==base and ledger()==before)
 return dict(scope='NATIVE_READ_ADAPTER_ONLY_NOT_HTTP',checks=3,parent=str(parent),acquisition=str(acquisition),company=str(company),clock_changed=False)
