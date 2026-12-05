"""Company-recurring42 policies and entry rendering; no database or timer."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from datetime import date,datetime,timedelta,timezone
from unittest.mock import patch,AsyncMock
from contextlib import nullcontext
from types import SimpleNamespace
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penawaran_gate as quote,berulang_perusahaan_gate as gate,otomasi_perusahaan_gate as prior,jurnal_berulang_tampilan as view,jurnal_berulang_web as routes,jurnal_berulang as domain
class Row:
    def __init__(self,value):self.value=value
    def fetchone(self):return(self.value,)
class Read:
    def __init__(self,wrong=None):self.seen=[];self.wrong=wrong
    def execute(self,q,p=None):
        self.seen.append(q)
        if q==quote.FOOTPRINT:return Row(False) # Legacy42 unit boundary; native43 is tested separately.
        for sql,params,value in gate.checks():
            if q==sql and p==params:return Row('wrong'if q==self.wrong else value)
        if q==gate.FOOTPRINT:return Row(True)
        raise AssertionError('Unexpected metadata query')
class Gate(unittest.TestCase):
    def test_unreviewed42_only_probes_successor_without_starting_writer(self):
        with patch.object(gate,'EXPECTED','0'*64):
            c=Read();self.assertFalse(gate.ready(c));self.assertEqual(c.seen,[quote.FOOTPRINT])
    def test_successor_validates_every_prior_pin_and_partial_install_fails(self):
        with patch.multiple(gate,EXPECTED='a'*64,RECURRING36_AFTER='b'*64,NUMBERS37_AFTER='c'*64):
            self.assertTrue(gate.ready(Read()))
            for q,p,v in gate.checks():self.assertFalse(gate.ready(Read(q)),q[:70])
    def test_partial42_is_not_mistaken_for_an_unchanged41(self):
        with patch.object(gate,'EXPECTED','0'*64):
            c=Read();self.assertFalse(prior.ready(c));self.assertEqual(c.seen,[gate.FOOTPRINT,quote.FOOTPRINT])
    def test_persistent_bridge41_catalogue_remains_the_same(self):
        from app import otomasi_perusahaan_startup41 as bridge
        self.assertEqual((prior.CATALOG,prior.EXPECTED,prior.MIGRATION_SHA),(bridge.CATALOG,bridge.EXPECTED,bridge.MIGRATION_SHA))
def fixture():
    actor=uuid4();root=uuid4();ident=uuid4()
    row=dict(id=ident,akar_id=root,versi=2,aksi='ubah',nomor='JUB-2026-000001',referensi='Asuransi <uji>',mulai=date(2026,1,31),interval_bulan=1,selesai=date(2026,3,31),baris=[dict(akun='Beban A',deskripsi='Bulanan',debit=60000000,kredit=0),dict(akun='Beban B',deskripsi='',debit=40000000,kredit=0),dict(akun='Utang',deskripsi='',debit=0,kredit=100000000)],pengguna_id=actor,waktu=datetime.now(timezone.utc))
    state=dict(status='aktif',pelaksana='sistem',jumlah_berhasil=1,berikutnya='2026-02-28',ordinal_berikutnya=2,pernah_dicoba=True,terakhir_gagal=None)
    return row,state,actor
class Views(unittest.TestCase):
    def test_all_operational_states_render_without_claiming_a_posting(self):
        row,state,actor=fixture()
        for status in ('aktif','tertahan','worker_belum_dikonfirmasi','sistem_belum_siap','selesai','dihapus'):
            state['status']=status;html=view.detail(row,state,[],[],company_label='Perusahaan Uji',created_by='Pembuat',changed_by='Editor')
            self.assertIn('Perusahaan Uji',html);self.assertIn('Pembuat',html);self.assertIn('Editor',html)
            self.assertNotIn('mengambil tanggung jawab',html);self.assertNotIn('Penanggung jawab',html)
    def test_current_failure_lists_reason_and_cooldown_in_wib_but_old_version_does_not(self):
        row,state,actor=fixture()
        state.update(status='tertahan',terakhir_gagal=dict(versi_id=str(row['id']),alasan='periode',tanggal='2026-02-28'),coba_lagi_setelah=datetime.now(timezone.utc)+timedelta(minutes=4))
        label=view.status_text(state,row)
        self.assertIn('Menunggu coba ulang sampai',label);self.assertIn('WIB',label);self.assertIn('terkunci',label)
        self.assertIn('Menunggu coba ulang sampai',view.listing([row],{row['akar_id']:state},1))
        state['coba_lagi_setelah']=datetime.now(timezone.utc)-timedelta(seconds=1)
        self.assertIn('Menunggu pemrosesan',view.status_text(state,row))
        state['terakhir_gagal']['versi_id']=str(uuid4());state['status']='aktif'
        self.assertEqual(view.status_text(state,row),'Terjadwal')
    def test_health_is_separate_from_a_failed_receipt(self):
        row,state,actor=fixture();state.update(status='worker_belum_dikonfirmasi',terakhir_gagal=dict(versi_id=str(row['id']),alasan='akun'))
        label=view.status_text(state,row)
        self.assertIn('Pelaksana belum terkonfirmasi',label);self.assertIn('Akun tidak aktif',label)
    def test_cooldown_stays_visible_while_health_is_stale_or_unavailable(self):
        row,state,actor=fixture()
        state.update(terakhir_gagal=dict(versi_id=str(row['id']),alasan='periode',tanggal='2026-02-28'),coba_lagi_setelah=datetime.now(timezone.utc)+timedelta(minutes=1))
        for status,label in [('worker_belum_dikonfirmasi','Pelaksana belum terkonfirmasi'),('sistem_belum_siap','Sistem belum siap')]:
            state['status']=status;text=view.status_text(state,row)
            self.assertIn(label,text);self.assertIn('Menunggu coba ulang sampai',text);self.assertIn('WIB',text)
            self.assertIn('Menunggu coba ulang sampai',view.listing([row],{row['akar_id']:state},1))
            self.assertIn('Menunggu coba ulang sampai',view.detail(row,state,[],[]))
    def test_system_receipt_has_source_actor_version_calculation_and_time(self):
        row,state,actor=fixture()
        event=dict(id=uuid4(),ordinal=2,tanggal=date(2026,2,28),pengguna_id=uuid4(),waktu='2026-12-05T01:02:03Z',snapshot=dict(mesin=42,pelaksana='sistem',asal_pelaksanaan='otomatis',nomor_jadwal=row['nomor'],versi=2,pembuat_versi=actor,baris=row['baris']))
        html=view.execution_audit(event,{str(actor):'Pembuat <lama>'})
        for value in ('Sistem','JUB-2026-000001','Pembuat &lt;lama&gt;','28-02-2026','WIB','Beban A','Utang'):self.assertIn(value,html)
        self.assertNotIn('<lama>',html)
        event['snapshot'].pop('mesin')
        html=view.execution_audit(event,{str(event['pengguna_id']):'Manusia historis'})
        self.assertIn('Pelaksana historis',html);self.assertIn('Manusia historis',html);self.assertNotIn('Dasar pelaksanaan',html)
    def test_audit_lookup_normalizes_json_and_database_actor_ids_to_one_uuid_array(self):
        from app import db
        from uuid import UUID
        row,state,actor=fixture();other=uuid4();seen=[]
        class C:
            def execute(self,q,p=()):
                if 'SET TRANSACTION'in q:return None
                if 'SELECT nama'in q:return SimpleNamespace(fetchone=lambda:('Perusahaan Uji',))
                seen.extend(p[0]);return[(i,'Pelaku','manusia')for i in p[0]]
        with patch.object(db,'identitas',return_value=nullcontext(C())):
            title,labels=routes.audit_context(uuid4(),[row],[dict(pengguna_id=other,snapshot=dict(pembuat_versi=str(actor)))],row)
        self.assertTrue(all(isinstance(i,UUID)for i in seen));self.assertEqual(set(seen),{actor,other});self.assertEqual(len(seen),2)
        self.assertEqual(title,'Perusahaan Uji');self.assertIn(str(actor),labels)
    def test_detail_renderer_preserves_known_original_and_latest_human(self):
        row,state,actor=fixture();original=dict(row,pengguna_id=uuid4(),versi=1)
        labels={str(actor):'Editor',str(original['pengguna_id']):'Pembuat'}
        with patch.object(routes,'audit_context',return_value=('Perusahaan Uji',labels)):
            html=routes.render_detail((actor,uuid4(),'csrf'),row,state,[row],[],original)
        self.assertIn('Pembuat',html);self.assertIn('Editor',html);self.assertIn('Perusahaan Uji',html)
class DeletedEntry(unittest.IsolatedAsyncioTestCase):
    async def test_old_edit_link_keeps_the_same_audit_as_detail(self):
        row,state,actor=fixture();row['aksi']='hapus';state.update(status='dihapus',berikutnya=None)
        company=uuid4();active=(actor,company,'csrf');req=SimpleNamespace(url=SimpleNamespace(path=domain.BASE+'/'+str(row['akar_id'])+'/ubah',query=''),cookies={})
        with patch.object(routes,'session',return_value=active),patch.object(routes.web,'_session',return_value=active),patch.object(routes.web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(routes.web,'_principal',return_value=nullcontext(object())),patch.object(routes,'available'),patch.object(domain,'source',return_value=row),patch.object(domain,'status',return_value=state),patch.object(domain,'versions',return_value=[row]),patch.object(domain,'executions',return_value=[]),patch.object(domain,'original',return_value=row),patch.object(routes,'audit_context',return_value=('Perusahaan Uji',{str(actor):'Pembuat diketahui'})):
            response=routes.open_form(req,row['akar_id'],'ubah')
            parts=[part async for part in response.body_iterator]
            content=''.join(part.decode()if isinstance(part,bytes)else part for part in parts)
        self.assertIn('Perusahaan Uji',content);self.assertIn('Pembuat diketahui',content);self.assertNotIn('Alihkan',content)
class Startup(unittest.IsolatedAsyncioTestCase):
    async def test_no_worker_starts_when_posting_is_off(self):
        from app import main,jurnal_berulang_runner as runner
        flags=dict(LAJUR_JURNAL_BERULANG_ENABLED='1',LAJUR_JURNAL_BERULANG_RUNNER_ENABLED='1',LAJUR_JURNAL_MANUAL_ENABLED='1',LAJUR_POSTING_ENABLED='0')
        with patch.dict('os.environ',flags),patch.object(runner,'serve',AsyncMock())as serve:
            await main.start_recurring()
            self.assertIsNone(main.app.state.recurring_task);serve.assert_not_called()
    async def test_enabled_start_uses_bounded_system_adapter(self):
        from app import main,jurnal_berulang_runner as runner
        flags=dict(LAJUR_JURNAL_BERULANG_ENABLED='1',LAJUR_JURNAL_BERULANG_RUNNER_ENABLED='1',LAJUR_JURNAL_MANUAL_ENABLED='1',LAJUR_POSTING_ENABLED='1')
        with patch.dict('os.environ',flags),patch.object(runner,'serve',AsyncMock())as serve:
            await main.start_recurring();task=main.app.state.recurring_task
            self.assertIsNotNone(task);await task;serve.assert_awaited_once_with(main.app.state.recurring_stop)
            main.app.state.recurring_stop.set()
            main.app.state.recurring_task=None;main.app.state.recurring_stop=None
if __name__=='__main__':unittest.main()
