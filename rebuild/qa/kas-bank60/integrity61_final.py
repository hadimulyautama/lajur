"""Read back browser outcomes, preserve every old table around evidence operations."""
import sys,json
from pathlib import Path
from uuid import uuid4
sys.path[:0]=['/candidate/rebuild','/candidate/rebuild/qa/kas-bank-des7','/candidate/rebuild/qa/kas-bank60']
from pg59_fixture import connect
from matching_pg59 import snapshot
from lifecycle_readiness61 import snap,setup,TABLES
from app import rekonsiliasi_bank_api as api
OUT=Path('/tmp/kasbank60/integrity-final');OUT.mkdir(exist_ok=False);checks=[]
def ok(v,label):assert v,label;checks.append(label);(OUT/'progress.json').write_text(json.dumps(checks))
def capture():
 with connect()as c:
  c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');setup(c);v=snap(c,150);c.rollback();return v
case=json.loads(Path('/tmp/kasbank60/browser-case/case.json').read_text());b1,b2,fee=[r['id']for r in case['rows']]
with connect()as admin,connect('lajur_pilot_a')as a:
 edges=admin.execute('SELECT cocok_id,baris_bank_id,jurnal_id,urutan,jumlah_minor FROM lajur.kas_bank_alokasi WHERE baris_bank_id=ANY(%s::uuid[])ORDER BY baris_bank_id',([b1,b2],)).fetchall()
 ok(len(edges)==2 and len({e[0]for e in edges})==1 and all(str(e[2])==case['journal']and e[3]==case['ordinal']and e[4]==7500 for e in edges),'Actual browser committed one existing journal to two same-account/direction/IDR bank rows')
 ok(admin.execute('SELECT count(*)FROM lajur.kas_bank_alokasi WHERE baris_bank_id=%s',(fee,)).fetchone()==(0,),'Actual browser fee remains unmatched')
 ok(admin.execute('SELECT count(*),sum(jumlah_minor)FROM lajur.kas_bank_baris_bank WHERE id=%s',(fee,)).fetchone()==(1,-500),'Fee evidence preserved without duplicate')
 ok(admin.execute("SELECT count(*)FROM lajur.kas_bank_bukti_peristiwa e JOIN lajur.kas_bank_baris_bank s ON(s.perusahaan_id,s.id)=(e.perusahaan_id,e.asal_id)WHERE s.referensi='HTTP61-REPLACEMENT'AND e.aksi='batal'AND e.alasan='Duplikat bukti sintetis · QA browser'").fetchone()==(1,),'Actual mobile cancellation preserves reason and original evidence')
 ok(admin.execute('SELECT count(*)FROM lajur.jurnal').fetchone()==(8,)and admin.execute('SELECT count(*)FROM lajur.baris_jurnal').fetchone()==(16,),'Eight fixture journals/sixteen lines unchanged after browser reconciliation and cancellation')
 before=capture();(OUT/'before.private.json').write_text(json.dumps(before,default=str))
 revision=a.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
 statement=api.write(a,'manual',uuid4(),revision,dict(akun='1130',tanggal='2026-12-07',jumlah_minor=1,referensi='ALL142-INTEGRITY',deskripsi='Synthetic only',konfirmasi_sumber='rekening_koran_bank'))
 journal=a.execute("SELECT jurnal_id FROM lajur.jurnal_manual WHERE nomor='P1 in1000'AND aksi='buat'").fetchone()[0]
 group=api.write(a,'cocok',uuid4(),revision+1,dict(akun='1130',alokasi=[dict(baris_bank=statement['id'],jurnal=str(journal),urutan=1,jumlah_minor=1)],catatan='Alloldfacts proof'))
 api.write(a,'batal',uuid4(),revision+2,dict(akun='1130',cocok_id=group['id'],alasan='Alloldfacts proof'))
 after=capture();old={k:v for k,v in before['tables'].items()if k not in TABLES};assert len(old)==142
 ok(all(after['tables'][k]==v for k,v in old.items()),'Fresh manual/match/cancel window preserves ALL142 pre-existing table facts including registry and VAT60')
 ok(before['sequences']==after['sequences'],'Evidence-only operations preserve all four pre-existing sequences')
 ok(before['global_roles']==after['global_roles'],'Existing global role bindings unchanged')
 # Finish the prior account-edge run after discovering legitimate metadata audit sequence movement.
 edgeout=Path('/tmp/kasbank60/edges61');previous=json.loads((edgeout/'progress.json').read_text());assert previous[-1]=='Inactive-account cancellation leaves immutable source readable'
 ok(admin.execute("SELECT peran,aktif FROM lajur.keanggotaan WHERE pengguna_id=(SELECT pengguna_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a')AND perusahaan_id=(SELECT perusahaan_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a')").fetchone()==('admin',True),'Period-role test authority restored')
 glbefore=snapshot(admin);seqbefore=dict(glbefore['sequences'])
 a.execute("SELECT lajur.ubah_rekening('1139','Nama fixture metadata audit','aset','debit','1100',false)")
 glafter=snapshot(admin);seqafter=dict(glafter['sequences'])
 ok({k:v for k,v in glbefore.items()if k!='sequences'}=={k:v for k,v in glafter.items()if k!='sequences'},'Metadata rename preserves canonical GL and journal identity facts')
 ok(seqafter['audit_rekening_id_seq']==seqbefore['audit_rekening_id_seq']+1 and all(seqafter[k]==v for k,v in seqbefore.items()if k!='audit_rekening_id_seq'),'Metadata rename advances account audit only; other three sequences unchanged')
 edge=dict(status='PASS_NATIVE61_PERIOD_ROLE_ARCHIVE_WITH_METADATA_AUDIT',checks=previous+checks[-2:],count=len(previous)+2,continuation='First13 functional checks already completed; final assertion separated legitimate account audit sequence movement; no repeated lifecycle writes',hosted=False,full_ci=False)
 (edgeout/'result.json').write_text(json.dumps(edge,indent=2)+'\n')
 result=dict(status='PASS_FINAL_BROWSER_AND_ALL142_FACTS',checks=checks,count=len(checks),browser_desktop=True,browser_mobile_viewport=[390,844],mobile_document_width=390,synthetic_only=True,transport='QA ASGI real DB/session/principal middleware via loopback proxy; buffers streaming; not production wiring',hosted=False,full_ci=False)
 (OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
