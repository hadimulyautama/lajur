"""Ownership generation, transport scope and outcome tests, no DB or timer."""
import asyncio,copy,json,sys,unittest
from pathlib import Path
from uuid import uuid4,UUID
from unittest.mock import patch,AsyncMock
from contextlib import ExitStack,nullcontext
from types import SimpleNamespace
from starlette.datastructures import FormData
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_dimuka as p,biaya_dimuka_penanggung as d,biaya_dimuka_penanggung_web as r,biaya_dimuka_penanggung_tampilan as v,biaya_dimuka_runner as runner,jadwal_runner as scheduler

def case():
    actor,company,root,old=uuid4(),uuid4(),uuid4(),uuid4();event=uuid4()
    values=dict(csrf='csrf',company=str(company),permintaan=str(uuid4()),revisi='1',basis_penugasan='',basis_pengakuan=json.dumps([str(event)]),target=str(actor)+'|lajur_pilot_b|12345',alasan='Admin terdahulu tidak lagi bertugas',fingerprint='')
    row=dict(versi=1,id=uuid4(),aksi='buat',nomor='BDM-2026-1',nilai=12001)
    state=dict(penugasan=None,penanggung_jawab=dict(pengguna=str(old)),berikutnya='2026-02-15',otorisasi_aktif=False,diakui=4000,sisa=8001,ordinal_berikutnya=2)
    return values,(actor,company,'session'),root,row,state,event

class Parsing(unittest.TestCase):
    def test_generation_null_only_default_and_uuid_is_exact(self):
        self.assertIsNone(p.assignment({'basis_penugasan':''}));key=uuid4();self.assertEqual(p.assignment({'basis_penugasan':str(key)}),key)
        for raw in(None,False,0,'null','0','x'):
            with self.subTest(raw=raw),self.assertRaises(d.Invalid):p.assignment({'basis_penugasan':raw})
    def test_duplicate_unknown_and_missing_fields_rejected(self):
        values,*_=case();self.assertEqual(d.form_values(FormData(values)),dict(values,aksi='simpan'))
        for bad in(FormData([*values.items(),('target','other')]),FormData([*values.items(),('unknown','x')]),FormData({k:v for k,v in values.items()if k!='basis_penugasan'})):
            self.assertRaises(d.Invalid,d.form_values,bad)
    def test_target_requires_user_role_and_bound_oid(self):
        values,*_=case();actor,role,oid=d.target(values['target']);self.assertEqual(role,'lajur_pilot_b');self.assertEqual(oid,12345)
        for raw in(str(actor),'|'.join((str(actor),'postgres','12345')),'|'.join((str(actor),role,'0')),'|'.join((str(actor),role,'4294967296'))):self.assertRaises(d.Invalid,d.target,raw)
    def test_reason_no_control_or_empty(self):
        for raw in('',' ','a\nb','a\tb','x'*241,'a\x7fb'):
            self.assertRaises(d.Invalid,d.reason,dict(alasan=raw))
    def test_transport_uses_real_duplicate_and_empty_secret_rejection(self):
        for raw in('{}','{"lajur_pilot_b":""}','{"lajur_pilot_b":"a","lajur_pilot_b":"b"}'):
            with patch.dict('os.environ',{'LAJUR_ROLE_PASSWORDS_JSON':raw}):
                if raw=='{}':self.assertEqual(d.roles(),[])
                else:self.assertRaises(d.Invalid,d.roles)

class Preview(unittest.TestCase):
    def environment(self,row,state,event):
        s=ExitStack();s.enter_context(patch.object(p,'source',return_value=row));s.enter_context(patch.object(p,'status',return_value=state));s.enter_context(patch.object(p,'current_success',return_value=[dict(id=event)]));s.enter_context(patch.object(d,'choices',side_effect=lambda company,**kw:dict(items=[dict(value=kw['selected'],label='Admin B')])));s.enter_context(patch.object(d,'context',return_value=dict(nomor='BDM-2026-1',referensi='Asuransi',perusahaan='Perusahaan Contoh',dari='Admin A')));return s
    def test_oracle_unchanged_values_and_next_ordinal(self):
        x,a,root,row,state,e=case()
        with self.environment(row,state,e):out=d.preview(object(),a,root,x,b'x'*32)
        self.assertEqual((out['snapshot']['nilai'],out['snapshot']['diakui'],out['snapshot']['sisa'],out['snapshot']['ordinal']),(12001,4000,8001,2));self.assertEqual(len(out['fingerprint']),64)
    def test_generation_and_success_basis_stale_are_rejected(self):
        x,a,root,row,state,e=case()
        for changes in({'penugasan':str(uuid4())},{'otorisasi_aktif':True},{'berikutnya':None}):
            with self.environment(row,dict(state,**changes),e):self.assertRaises(d.Invalid,d.preview,object(),a,root,x,b'x'*32)
        with self.environment(row,state,uuid4()):self.assertRaises(d.Invalid,d.preview,object(),a,root,x,b'x'*32)
    def test_aba_distinct_assignment_even_same_actor_is_stale(self):
        x,a,root,row,state,e=case();x['basis_penugasan']=str(uuid4());state['penugasan']=str(uuid4())
        with self.environment(row,state,e):self.assertRaises(d.Invalid,d.preview,object(),a,root,x,b'x'*32)
    def test_hmac_binds_target_oid_reason_actor_and_request(self):
        x,a,root,row,state,e=case()
        with self.environment(row,state,e):
            first=d.preview(object(),a,root,x,b'x'*32)['fingerprint']
            for change in({'alasan':'Koreksi alasan'},{'target':x['target'].replace('12345','12346')},{'permintaan':str(uuid4())}):self.assertNotEqual(first,d.preview(object(),a,root,dict(x,**change),b'x'*32)['fingerprint'])
            self.assertNotEqual(first,d.preview(object(),(uuid4(),a[1],a[2]),root,x,b'x'*32)['fingerprint'])
    def test_target_transport_rechecked_before_write(self):
        x,a,root,row,state,e=case()
        with self.environment(row,state,e),patch.object(d,'choices',return_value=dict(items=[])):self.assertRaises(d.Invalid,d.preview,object(),a,root,x,b'x'*32)

class OwnershipLineageHold(unittest.TestCase):
    def test_unstarted_corrected_version_keeps_owner_after_handoff_history(self):
        from datetime import date
        from app import biaya_dimuka_web as web
        owner,other=uuid4(),uuid4()
        row=dict(aksi='ubah',id=uuid4(),pengguna_id=owner,prinsipal='lajur_pilot_b',prinsipal_oid=12345,tanggal=date(2026,1,10))
        state=dict(jumlah_berhasil=0,penugasan=None,pernah_dialihkan=True,penanggung_jawab=dict(pengguna=str(owner),prinsipal='lajur_pilot_b',oid=12345))
        class Conn:
            def __init__(self,who):self.who=who
            def execute(self,q,args=()):
                value=self.who if 'session_user::name'in q else(True,)
                return SimpleNamespace(fetchone=lambda:value)
        with patch.object(web.correction,'configured',return_value=True),patch.object(p,'current_success',return_value=[]):
            self.assertIn('penanggung jawab aktif',web.hold(Conn((other,'lajur_pilot_a',12344)),row,state))
            self.assertEqual(web.hold(Conn((owner,'lajur_pilot_b',12345)),row,state),'')
    def test_old_unstarted_without_handoff_retains_existing_admin_edit(self):
        from datetime import date
        from app import biaya_dimuka_web as web
        row=dict(aksi='buat',id=uuid4(),tanggal=date(2026,1,10));state=dict(jumlah_berhasil=0,penugasan=None,pernah_dialihkan=False)
        class Conn:
            def execute(self,q,args=()):
                if 'session_user'in q:raise AssertionError('Legacy n0 must retain its existing policy')
                return SimpleNamespace(fetchone=lambda:(True,))
        with patch.object(web.correction,'configured',return_value=True),patch.object(p,'current_success',return_value=[]):self.assertEqual(web.hold(Conn(),row,state),'')

class WorkerGeneration(unittest.IsolatedAsyncioTestCase):
    def test_selected_token_required_and_null_is_not_latest(self):
        root,key=uuid4(),uuid4();selected=dict(versi=1,ordinal=2)
        for value in('missing','',0,False,'malformed'):
            row=dict(selected)
            if value!='missing':row['penugasan']=value
            self.assertRaises(ValueError,runner.dispatch_args,root,row,key)
        self.assertEqual(runner.dispatch_args(root,dict(selected,penugasan=None),key),(root,1,2,key,None))
        assignment=uuid4();self.assertEqual(runner.dispatch_args(root,dict(selected,penugasan=str(assignment)),key)[-1],assignment)
    async def test_bad_selection_never_dispatches_and_closes_connections(self):
        opened=[];closed=[];writes=[]
        class Cursor:
            def __init__(self,rows):self.rows=rows
            async def fetchone(self):return self.rows[0]if self.rows else None
            async def fetchall(self):return self.rows
        async def connect(role=None):
            opened.append(role)
            class Conn:
                async def execute(self,q,args=()):
                    if 'FROM lajur.prinsipal'in q:return Cursor([('lajur_pilot_b',)])
                    if 'registri_penanggung'in q:return Cursor([(runner.owner.MIGRATION_SHA,)])
                    if 'jatuh_tempo40'in q:return Cursor([({'akar':str(uuid4()),'versi':1,'ordinal':2},)])if not args[1]else Cursor([])
                    if 'jalankan_pengakuan40'in q:writes.append(args)
                    return Cursor([(None,)])
                async def close(self):closed.append(role)
                async def commit(self):pass
            return Conn()
        with patch.object(runner.owner,'async_ready',AsyncMock(return_value=True)):
            out=await runner.tick(runner.State(),asyncio.Event(),connect=connect)
        self.assertEqual(writes,[]);self.assertEqual(opened,closed);self.assertEqual(out['errors'],1)
    def test_legacy_spec_retains_default_dispatch_contract(self):
        self.assertIsNone(scheduler.Spec(None,'a','b','c','d','legacy').dispatch_args)

class Outcomes(unittest.TestCase):
    def execute(self,ctx,*,known=None,preview=None):
        x,a,root,row,state,e=case();x['fingerprint']='a'*64;x['aksi']='simpan'
        with ExitStack()as s:
            for obj,name,val in((r,'session',a),(r,'parse',x),(r.web,'_principal',ctx),(r,'available',None),(d,'receipt',known),(d,'matches',True),(d,'preview',preview or dict(fingerprint='a'*64,snapshot={})),(r.web,'_settings',('test.up.railway.app',b'x'*32)),(d,'choices',dict(items=[]))):s.enter_context(patch.object(obj,name,return_value=val))
            writer=s.enter_context(patch.object(d,'store'))
            s.enter_context(patch.object(r,'response_page',side_effect=lambda t,b,a,**kw:SimpleNamespace(status_code=kw.get('status_code',200),body=b)))
            result=r.save(SimpleNamespace(),root,FormData(x));return result,writer.call_count
    def test_known_receipt_skips_new_preview_after_later_generation(self):
        out,n=self.execute(nullcontext(object()),known=dict(id=uuid4()));self.assertEqual((out.status_code,n),(303,0))
    def test_commit_unknown_preserves_intent_and_never_success(self):
        class Conn:
            def __enter__(self):return object()
            def __exit__(self,*args):raise psycopg.OperationalError('commit response lost')
        out,n=self.execute(Conn());self.assertEqual((out.status_code,n),(503,1));self.assertIn('data-uncertain="1"',out.body);self.assertIn('data-retry',out.body);self.assertNotIn('data-stock-cancel',out.body.split('</form>')[0])
    def test_redirect_after_committing_context(self):
        class Conn:
            def __enter__(self):return object()
            def __exit__(self,*args):self.committed=True
        c=Conn();out,n=self.execute(c);self.assertTrue(c.committed);self.assertEqual((out.status_code,n),(303,1))
    def test_new_action_has_document_parent_for_back_and_breadcrumb(self):
        from app.header_navigasi import route
        root=uuid4();base=p.BASE+'/'+str(root)
        self.assertEqual(route(base+'/penanggung-jawab')[1],[(p.BASE,'Biaya Dibayar di Muka'),(base,'Detail'),('','Alihkan Penanggung Jawab')])
    def test_streamed_scaffold_and_final_labels_have_distinct_ids(self):
        from html.parser import HTMLParser
        class Tags(HTMLParser):
            def __init__(self,html):super().__init__();self.ids=[];self.labels=[];self.feed(html)
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if 'id'in a:self.ids.append(a['id'])
                if tag=='label'and 'for'in a:self.labels.append(a['for'])
        x,*_=case();loading=Tags(v.editor(uuid4(),x,loading=True));final=Tags(v.editor(uuid4(),x))
        self.assertEqual(len(set(loading.ids+final.ids)),len(loading.ids+final.ids))
        self.assertEqual(final.labels,['prepaid-owner-alasan']);self.assertIn(final.labels[0],final.ids)
    def test_initial_picker_metadata_is_available_to_shared_client(self):
        x,*_=case();html=v.editor(uuid4(),x,dict(items=[dict(value=x['target'],label='<Admin B>')],more=False))
        body=html.split('</form>')[0]
        self.assertIn('data-choices',body);self.assertIn('\\u003cAdmin B\\u003e',body);self.assertNotIn('<Admin B>',body)
    def test_context_visible_before_selecting_target(self):
        x,*_=case();html=v.editor(uuid4(),x,context=dict(nomor='BDM-2026-1',referensi='<Asuransi>',perusahaan='Perusahaan Contoh',dari='Admin A'))
        body=html.split('</form>')[0]
        for value in('BDM-2026-1','&lt;Asuransi&gt;','Perusahaan Contoh','Admin A'):self.assertIn(value,body)
        self.assertNotIn('<Asuransi>',body)
    def test_route_precedes_generic_financial_post(self):
        from app.main import app
        names=[route.path for route in app.routes]
        self.assertLess(names.index(p.BASE+'/{root}/penanggung-jawab'),names.index(p.BASE+'/{root}/{kind}'))

if __name__=='__main__':unittest.main()
