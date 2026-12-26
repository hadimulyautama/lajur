"""Asset presentation contracts; no database, financial posting or browser session."""
from contextlib import contextmanager
from datetime import date,datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from uuid import UUID,uuid4
import sys,asyncio,os
from starlette.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_ui_web as ui,aset_register_web as register,aset_nonstok_web as purchase,aset_pengaturan62_web as settings,list_paging,aset_adapter62,aset_susut_web as depreciation,aset_susut_posting_web as monthly,aset_susut as calendar

class Tags(HTMLParser):
    def __init__(self,html):super().__init__();self.tags=[];self.feed(html)
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))

class Presentation(TestCase):
    def setUp(self):
        ui.reset_formal()
        self.asset=uuid4();self.company=uuid4();self.request=SimpleNamespace(cookies={'lajur_csrf':'csrf'},query_params={});self.active=(uuid4(),self.company)
        self.patches=[patch.object(register.web,'_page',lambda title,body,active:HTMLResponse(body)),patch.object(register.web,'_hidden',lambda csrf:'<input name="csrf" value="csrf">'),patch.object(register.web,'_company_hidden',lambda active:'<input name="company" value="'+str(self.company)+'">'),patch.object(register,'writable',lambda:True),patch.object(settings.gate,'writable',lambda:True)]
        for p in self.patches:p.start()
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        ui.reset_formal()
    def html(self,response):return response.body.decode()
    def test_register_error_uses_raw_values_and_preserves_request(self):
        key=str(uuid4());raw=dict(permintaan=key,revisi='3',nama='Nama baru & panjang',nomor='AST-2026-000001',kategori='Gudang',catatan='Catatan berubah',mode='tanpa')
        html=self.html(register.form_html(self.request,self.active,dict(id=self.asset,nama='Lama'), 'ubah_info',values=raw,error='Periksa isian'))
        tags=Tags(html).tags
        name=[a for t,a in tags if t=='input'and a.get('name')=='nama'][0]
        self.assertEqual(name['value'],raw['nama']);self.assertNotIn('value="Lama"',html)
        self.assertIn('value="'+key+'"',html);self.assertIn('name="nomor"',html)
        number=[a for t,a in tags if t=='input'and a.get('name')=='nomor'][0];self.assertIn('readonly',number)
    def test_purchase_source_is_named_and_linked_while_its_saved_note_is_kept(self):
        doc=uuid4();note='Dari Pembelian '+str(doc);item=dict(id=self.asset,revisi=2,nomor='AST-1',nama='Mesin',kategori='',catatan=note,mode='dengan')
        html=self.html(register.form_html(self.request,self.active,item,'ubah_info',source=(doc,'PA-2026-000002')));tags=Tags(html).tags
        self.assertIn('<a href="/pembelian-aset/dokumen/'+str(doc)+'?tab=tagihan">PA-2026-000002</a>',html)
        self.assertEqual([a['value']for t,a in tags if t=='input'and a.get('name')=='catatan'],[note])
        self.assertLess(html.index('<details'),html.index('name="catatan"'));self.assertGreater(html.index('</details>'),html.index('name="catatan"'))
        radios=[a for t,a in tags if t=='input'and a.get('type')=='radio']
        self.assertEqual([(a['name'],a['value'],'checked'in a,'required'in a)for a in radios],[('mode','belum_ditentukan',False,True),('mode','dengan',True,True),('mode','tanpa',False,True)])
        # A note the user wrote, or one without a canonical source, is never reinterpreted.
        for text,source in((note+' lalu dipindah',(doc,'PA-2')),(note,None)):
            html=self.html(register.form_html(self.request,self.active,dict(item,catatan=text),'ubah_info',source=source))
            self.assertNotIn('<details',html);self.assertIn('value="'+text+'"',html)
    def test_uncertain_editor_has_shared_guard_and_only_outcome_escape(self):
        key=str(uuid4());raw=dict(permintaan=key,revisi='0',nama='Mesin',nomor='',kategori='',catatan='',mode='tanpa')
        html=self.html(register.form_html(self.request,self.active,dict(id=self.asset),'tambah',values=raw,uncertain=True))
        tags=Tags(html).tags
        self.assertTrue(any(t=='form'and a.get('data-uncertain')=='1'for t,a in tags))
        self.assertTrue(any(t=='a'and'data-nav-outcome'in a and'/status/'+key in a['href']for t,a in tags))
        self.assertTrue(any(t=='fieldset'and'disabled'in a for t,a in tags))
        self.assertEqual([a['value']for t,a in tags if t=='input'and a.get('name')=='permintaan'],[key])
    def test_asset_account_form_has_no_seeded_choice_and_optional_pair(self):
        choices=[dict(kode='A100',nama='Aset tetap',kategori='aset',saldo_normal='debit'),dict(kode='L200',nama='Utang',kategori='liabilitas',saldo_normal='kredit'),dict(kode='E500',nama='Beban',kategori='beban',saldo_normal='debit')]
        state=dict(asset=dict(nama='Mesin'),profile=None,revision=0,choices=choices,locked=False)
        html=self.html(settings.render(self.request,self.active,self.asset,state))
        tags=Tags(html).tags;self.assertFalse(any(t=='option'and'selected'in a for t,a in tags))
        selects={a['name']:a for t,a in tags if t=='select'}
        for key in ('akun_aset','akun_dp','akun_utang'):self.assertIn('required',selects[key])
        for key in ('akun_beban','akun_akumulasi'):self.assertNotIn('required',selects[key])
        self.assertIn('L200',html);self.assertIn('tidak membuat jurnal',html)
    def test_locked_mapping_is_visible_without_write(self):
        state=dict(asset=dict(nama='Mesin'),profile=dict(akun_beban=None,akun_akumulasi=None),revision=2,choices=[],locked=True)
        html=self.html(settings.render(self.request,self.active,self.asset,state))
        self.assertIn('riwayat keuangan',html);self.assertTrue(any(t=='fieldset'and'disabled'in a for t,a in Tags(html).tags));self.assertNotIn('value="None"',html)
    def test_with_depreciation_requires_pair_without_starting_a_schedule(self):
        state=dict(asset=dict(nama='Mesin',mode='dengan'),profile=None,revision=0,choices=[],locked=False)
        html=self.html(settings.render(self.request,self.active,self.asset,state));tags=Tags(html).tags
        selects={a['name']:a for t,a in tags if t=='select'}
        self.assertIn('required',selects['akun_beban']);self.assertIn('required',selects['akun_akumulasi']);self.assertIn('tidak memulai',html)
    def test_augmentation_preserves_core_as_hidden_but_only_pair_is_editable(self):
        profile=dict(akun_aset='A1',akun_dp='A2',akun_utang='L1',akun_beban=None,akun_akumulasi=None,referensi='Sumber lama')
        state=dict(asset=dict(nama='Mesin',mode='tanpa'),profile=profile,revision=1,choices=[],locked=False,core_locked=True,can_add_depreciation_accounts=True)
        html=self.html(settings.render(self.request,self.active,self.asset,state));tags=Tags(html).tags
        selects={a['name']:a for t,a in tags if t=='select'}
        for key in ('akun_aset','akun_dp','akun_utang'):
            self.assertNotIn(key,selects);self.assertEqual([a['value']for t,a in tags if t=='input'and a.get('name')==key],[profile[key]])
        self.assertNotIn('disabled',selects['akun_beban']);self.assertNotIn('required',selects['akun_beban']);self.assertNotIn('required',selects['akun_akumulasi']);self.assertIn('tidak ada yang perlu disimpan',html);self.assertIn('A1 · Nama akun tidak tersedia',html)
    def test_only_with_depreciation_requires_the_pair_when_it_can_still_be_added(self):
        for mode,required in(('dengan',True),('tanpa',False),('belum_ditentukan',False)):
            state=dict(asset=dict(nama='Mesin',nomor='AST-1',mode=mode),profile=dict(akun_aset='A1',akun_dp='A2',akun_utang='L1',akun_beban=None,akun_akumulasi=None),revision=1,choices=[],locked=False,core_locked=True,can_add_depreciation_accounts=True)
            html=self.html(settings.render(self.request,self.active,self.asset,state));selects={a['name']:a for t,a in Tags(html).tags if t=='select'}
            with self.subTest(mode=mode):
                for key in('akun_beban','akun_akumulasi'):self.assertEqual('required'in selects[key],required)
                main=html[html.index('data-asset-context'):];self.assertEqual((main.count('<strong>Mesin</strong>'),main.count('<span>AST-1</span>'),main.count('<span>'+ui.MODES[mode]+'</span>')),(1,1,1))
    def test_purchase_source_is_linked_and_the_saved_reference_stays_as_written(self):
        source=(uuid4(),'PA-2026-000005');saved='Pembelian '+str(source[0])
        for reference,explained in((saved,True),('Profil lain',False)):
            state=dict(asset=dict(nama='Mesin',nomor='AST-1',mode='tanpa'),profile=dict(akun_aset='A1',akun_dp='A2',akun_utang='L1',referensi=reference),revision=1,choices=[],locked=False,source=source)
            html=self.html(settings.render(self.request,self.active,self.asset,state));tags=Tags(html).tags
            self.assertTrue(any(t=='a'and a['href'].startswith('/pembelian-aset/dokumen/'+str(source[0]))for t,a in tags if a.get('href')))
            self.assertEqual([a['value']for t,a in tags if t=='input'and a.get('name')=='referensi'],[reference])
            self.assertEqual('dicatat dari pembelian PA-2026-000005'in html,explained)
    def test_held_mapping_is_read_only_and_shows_the_saved_values(self):
        profile=dict(akun_aset='A1',akun_dp='A2',akun_utang='L1',akun_beban=None,akun_akumulasi=None,referensi='Sumber lama')
        state=dict(asset=dict(nama='Mesin',nomor='AST-1',mode='tanpa'),profile=profile,revision=1,choices=[],locked=False,core_locked=True,can_add_depreciation_accounts=True,held='Aset ini sudah disesuaikan.')
        refused=dict(profile,akun_beban='E9',akun_akumulasi='A9',referensi='Isian ditolak')
        for values in(None,refused):
            html=self.html(settings.render(self.request,self.active,self.asset,state,values));main=html[html.index('data-asset-context'):];tags=Tags(main).tags
            self.assertFalse([t for t,a in tags if t=='select'or t=='button'and'Simpan'in main]);self.assertTrue(any(t=='fieldset'and'disabled'in a for t,a in tags))
            self.assertIn('Aset ini sudah disesuaikan.',main);self.assertIn('Sumber lama',main);self.assertNotIn('Isian ditolak',main);self.assertNotIn('E9',main);self.assertNotIn('Simpan akun aset',main)
        html=self.html(settings.render(self.request,self.active,self.asset,state,refused,uncertain=True));self.assertIn('Kirim ulang isian',html);self.assertIn('value="E9"',html)
    def test_only_proven_adjustment_facts_hold_the_mapping(self):
        from app import aset_projection110 as projection
        for book,held in((None,False),(dict(adjustment_revision=0,pending_adjustment_source_count=0),False),(dict(adjustment_revision=None,unreadable=True),False),(dict(adjustment_revision=2),True),(dict(adjustment_revision=0,pending_adjustment_source_count=1),True)):
            with self.subTest(book=book),patch.object(projection,'canonical',lambda c,a:book):self.assertEqual(bool(settings.adjustment_hold(object(),self.asset)),held)
    def test_locked_account_names_are_full_readonly_text_with_hidden_contract(self):
        name='Peralatan produksi dan fasilitas untuk pengolahan hasil pertanian '+('& gudang '*20)
        profile=dict(akun_aset='A1',akun_dp='A2',akun_utang='L1',akun_beban=None,akun_akumulasi=None)
        state=dict(asset=dict(nama='Mesin'),profile=profile,revision=2,choices=[dict(kode='A1',nama=name,kategori='aset',saldo_normal='debit')],locked=True)
        html=self.html(settings.render(self.request,self.active,self.asset,state));tags=Tags(html).tags
        from html import escape
        self.assertIn(escape('A1 · '+name),html)
        self.assertTrue(any(t=='p'and a.get('class')=='asset-readonly'for t,a in tags))
        self.assertFalse(any(t=='select'for t,a in tags))
        for field,unused in settings.FIELDS:
            self.assertEqual([a['value']for t,a in tags if t=='input'and a.get('name')==field],[profile[field]or''])
        self.assertIn('overflow-wrap:anywhere',ui.STYLE)
    def test_journal_uses_three_desktop_columns_and_labeled_mobile_records(self):
        html=ui.journal_table([('<img src=x onerror=alert(1)>',12345678900,0),('A2',0,12345678900)],caption='Rincian <jurnal>',key='event')
        tags=Tags(html).tags
        self.assertIn('class="table-wrap"',html)
        self.assertTrue(any(t=='table'and'data-record-list'in a for t,a in tags))
        self.assertEqual(len([1 for t,a in tags if t=='th']),3)
        self.assertEqual([a['data-row-key']for t,a in tags if t=='tr'and'data-record-row'in a],['event:0','event:1'])
        self.assertEqual([a['data-record-label']for t,a in tags if t=='td'],['Akun','Debit','Kredit']*2)
        self.assertIn('&lt;img',html);self.assertFalse(any(t=='img'for t,a in tags))
        self.assertIn('Rincian &lt;jurnal&gt;',html);self.assertIn(ui.money(12345678900),html)
    def test_all_three_journal_renderers_use_shared_safe_table(self):
        from app import aset_susut_koreksi_web as correction
        event=uuid4();account='<svg onload=alert(1)>'
        @contextmanager
        def principal(*args,**kwargs):yield connection
        class Result:
            def __init__(self,value):self.value=value
            def fetchone(self):return self.value
            def fetchall(self):return self.value
        class Connection:
            def __init__(self,values):self.values=iter(values)
            def execute(self,*args):return Result(next(self.values))
        cases=[(purchase,lambda:purchase.journal(self.request,self.asset,event),[[(event,date(2026,12,20),account,100,0,'AST-J-1')],None]),(monthly,lambda:monthly.journal(self.request,self.asset,event),[(date(2026,12,20),100,uuid4(),datetime.now(timezone.utc)),[(account,100,0)],('SUSUT-1',),('AST-1','Mesin <uji>')]),(correction,lambda:correction.journal(self.request,self.asset,event),[(uuid4(),date(2026,12,20),datetime.now(timezone.utc)),[(account,100,0)],('BALIK-1',),('AST-1','Mesin <uji>')])]
        for module,call,values in cases:
            connection=Connection(values)
            with self.subTest(module=module.__name__),patch.object(module,'session',lambda request:self.active),patch.object(module.web,'_principal',principal),patch.object(purchase,'load',lambda *args:None):
                html=self.html(call());tags=Tags(html).tags
            self.assertTrue(any(t=='table'and'data-record-list'in a for t,a in tags))
            self.assertFalse(any(t=='svg'for t,a in tags));self.assertIn('&lt;svg',html)
            self.assertIn('asset-facts~.actions',html)
            if module is not purchase:self.assertIn('<strong>Mesin &lt;uji&gt;</strong><span>AST-1</span>',html)
    def test_readiness_form_names_the_asset_and_leaves_its_date_empty(self):
        item=dict(id=self.asset,revisi=2,nomor='AST-1',nama='Mesin <uji>',tanggal_tiba=date(2026,12,24),tanggal_siap=None)
        html=self.html(register.form_html(self.request,self.active,item,'catat_siap'));tags=Tags(html).tags
        self.assertIn('<strong>Mesin &lt;uji&gt;</strong><span>AST-1</span>',html)
        self.assertEqual([a.get('value','')for t,a in tags if t=='input'and a.get('name')=='tanggal'],[''])
        self.assertFalse([a for t,a in tags if t=='input'and a.get('name')in('nama','nomor')])
    def test_unmet_requirements_follow_state_and_never_assume_accounts_or_recognition(self):
        from app import aset_register
        root='/aset-tetap/'+str(self.asset);source=(uuid4(),date(2026,12,1),100,uuid4());full=dict(akun_beban='6100',akun_akumulasi='1590')
        def pending(writable=True,returned=None,**kw):
            state=dict(dict(mode='dengan',tiba=date(2026,12,24),siap=None,sources=[],profile=None),**kw)
            with patch.object(aset_register,'get',lambda c,i:dict(id=i,disposed_return=returned)),patch.object(aset_register,'_book_summaries',lambda c,i:None),patch.object(register,'writable',lambda:writable):return ' '.join(depreciation.pending_requirements(None,self.asset,state))
        html=pending()
        self.assertIn('href="'+root+'/form/catat_siap"',html);self.assertIn('Belum ada pengakuan aset aktif',html);self.assertIn('beban penyusutan dan akumulasi penyusutan belum dipetakan',html)
        self.assertNotIn('catat_siap',pending(writable=False));self.assertIn('Kesiapan penggunaan belum dicatat',pending(writable=False))
        html=pending(tiba=None);self.assertIn('/form/catat_tiba"',html);self.assertNotIn('catat_siap',html)
        self.assertIn('Ada 2 pengakuan',pending(sources=[source,source]));self.assertIn('Akun akumulasi penyusutan belum',pending(profile=dict(akun_beban='6100')))
        self.assertIn('/form/ubah_info"',pending(mode='belum_ditentukan'))
        self.assertEqual(pending(siap=date(2026,12,25),sources=[source],profile=full),'')
        html=pending(returned=dict(id=1));self.assertIn('telah diretur',html);self.assertNotIn('href',html)
    def test_empty_reversal_page_says_so_and_has_no_duplicate_back_link(self):
        from app import aset_susut_koreksi_web as correction
        @contextmanager
        def principal(*args,**kwargs):yield object()
        entry=dict(periode='2026-12',jumlah=100,jurnal=uuid4());row=dict(id=str(uuid4()),asal_id=str(entry['jurnal']),tanggal='2026-12-20',jumlah=100,verified=True,payload=dict(data=dict(alasan='Uji')))
        for journals,corrections in(([],[]),([entry],[row])):
            state=dict(actual=dict(total=0),nilai_buku_aktual=None,clean=True,held=None,book=None,journals=journals,corrections=corrections)
            with patch.object(correction,'session',lambda r:self.active),patch.object(correction.web,'_principal',principal),patch.object(correction.posting,'book_state',lambda c,a:state),patch.object(ui,'asset_context',lambda c,a:ui.asset_identity('AST-1','Mesin')):html=self.html(correction.detail(self.request,self.asset))
            self.assertIn('data-asset-context',html);self.assertNotIn('Riwayat posting',html)
            self.assertEqual('Belum ada pembalik penyusutan.'in html,not corrections);self.assertEqual(html.count('<ol>'),html.count('</ol>'))
    def test_reversal_page_separates_having_components_from_having_a_schedule(self):
        from app import aset_susut_koreksi_web as correction
        @contextmanager
        def principal(*args,**kwargs):yield object()
        for mode,scheduled in(('dengan',True),('tanpa',False)):
            state=dict(actual=dict(total=0),nilai_buku_aktual=None,clean=True,held=None,book=dict(mode=mode,adjustment_revision=2),journals=[],corrections=[])
            with patch.object(correction,'session',lambda r:self.active),patch.object(correction.web,'_principal',principal),patch.object(correction.posting,'book_state',lambda c,a:state),patch.object(ui,'asset_context',lambda c,a:''):html=self.html(correction.detail(self.request,self.asset))
            self.assertEqual(('memakai jadwal per komponen'in html,'tidak ada jadwal penyusutan'in html),(scheduled,not scheduled));self.assertIn('hanya memuat pembalik jurnal penyusutan tingkat aset',html)
    def test_backend_control_flags_restrict_offered_accounts(self):
        state=dict(asset=dict(nama='Mesin'),profile=None,revision=0,choices=[dict(kode='STOK',nama='Kontrol stok',kategori='aset',saldo_normal='debit',allowed_aset=False,allowed_dp=False,allowed_utang=False,allowed_beban=False,allowed_akumulasi=False)],locked=False)
        html=self.html(settings.render(self.request,self.active,self.asset,state));self.assertNotIn('value="STOK"',html)
    def test_uncertain_new_purchase_never_opens_another_database_connection(self):
        values=dict(permintaan=str(uuid4()),aset=str(self.asset),pemasok=str(uuid4()),jenis='langsung',tanggal='',referensi='INV asli',mata_uang='IDR')
        with patch.object(purchase.web,'_principal',side_effect=AssertionError('No reconnect after uncertain result')),patch.object(purchase.gate,'writable',lambda:True):
            html=self.html(purchase.new_form(self.request,self.active,uuid4(),v=values,uncertain=True))
        self.assertIn('data-uncertain="1"',html);self.assertIn(values['permintaan'],html);self.assertIn('INV asli',html)
    def test_dates_are_human_readable_without_changing_machine_months(self):
        self.assertEqual(ui.day('2026-02-20'),'20-02-2026')
        self.assertEqual(ui.day(datetime(2026,2,20,2,15,tzinfo=timezone.utc)),'20-02-2026 09:15 WIB')
        self.assertEqual(ui.day('2026-02'),'2026-02')

    def test_formal_activation_has_one_action_without_internal_policy_selects(self):
        ui._formal_verified.set(True)
        state=dict(nama='Mesin',sources=[(uuid4(),date(2026,12,7),100000000,uuid4())],profile=dict(akun_beban='BEBAN',akun_akumulasi='AKUM'),account_choices=[],automation={})
        with patch.object(depreciation.gate,'writable',lambda:True):html=self.html(depreciation.formal_editor(self.request,self.active,self.asset,state,'mulai'))
        tags=Tags(html).tags
        self.assertIn('Aktifkan Penyusutan',html);self.assertNotIn('Finance simulasi',html)
        self.assertFalse(any(t=='select'and a.get('name')in('metode','prorata','kebijakan')for t,a in tags))
        self.assertTrue(any(t=='input'and a.get('name')=='mulai'for t,a in tags));self.assertTrue(any(t=='button'and'data-activation-save'in a for t,a in tags))
        self.assertIn('/pratinjau/mulai',html);self.assertIn('tanggal 20',html)
    def test_normal_formal_monthly_routes_reject_before_domain_access(self):
        def session(request):ui._formal_verified.set(True);return self.active
        with patch.object(monthly,'session',session),patch.object(monthly.domain,'save_review',side_effect=AssertionError('No monthly review')),patch.object(monthly.domain,'post',side_effect=AssertionError('No manual month posting')):
            from fastapi import HTTPException
            for function,args in((monthly.review,(self.request,self.asset)),(monthly.preview,(self.request,self.asset,'2026-12')),(monthly.save,(self.request,self.asset,'posting',None))):
                with self.assertRaises(HTTPException)as error:function(*args)
                self.assertEqual(error.exception.status_code,404)
    def test_legacy_invalid_monthly_form_retains_its_raw_input(self):
        raw=dict(event=str(uuid4()),permintaan=str(uuid4()),fingerprint='bad',periode='2026-12')
        def session(request):ui.reset_formal();return self.active
        with patch.object(monthly,'session',session),patch.object(ui,'submitted',lambda *args:raw),patch.object(monthly.domain,'parse',side_effect=monthly.domain.Invalid('Fingerprint wajib.')),patch.object(monthly.gate,'writable',lambda:True):
            html=self.html(monthly.save(self.request,self.asset,'posting',None))
        self.assertIn('2026-12',html);self.assertIn(raw['permintaan'],html);self.assertIn('Fingerprint wajib.',html)
    def test_formal_then_legacy_session_resets_presentation_context(self):
        from app import aset_startup63
        flag=[True]
        @contextmanager
        def principal(*args,**kwargs):yield object()
        with patch.object(register,'enabled',lambda:True),patch.object(register.web,'_session',lambda r:self.active),patch.object(register.web,'_principal',principal),patch.object(register.gate,'ready',lambda c:True),patch.object(aset_adapter62,'formal',lambda c:flag[0]),patch.object(aset_startup63,'installed',lambda c:True):
            register.session(self.request);self.assertTrue(ui.formal())
            flag[0]=False;register.session(self.request);self.assertFalse(ui.formal())
    def test_readonly_activation_preview_uses_server_clock_and_never_stores(self):
        from starlette.datastructures import FormData
        source=uuid4();state=dict(nama='Mesin',mode='dengan',siap=date(2026,12,7),sources=[(source,date(2026,12,7),100000000,uuid4())],plan=None,audit=[],profile=dict(akun_beban='BEBAN',akun_akumulasi='AKUM'),account_choices=[],automation=dict(status='belum_aktif',available=True),server_today=date(2026,12,7))
        values=dict(csrf='csrf',company=str(self.company),permintaan=str(uuid4()),event=str(uuid4()),pengakuan_id=str(source),mulai='25-12-2026',metode='garis_lurus',umur_bulan='12',residu='0',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Aktivasi dipilih')
        def session(request):ui._formal_verified.set(True);return self.active
        @contextmanager
        def principal(*args,**kwargs):yield object()
        with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'1'}),patch.object(depreciation,'session',session),patch.object(depreciation.web,'_principal',principal),patch.object(depreciation,'formal_state',lambda *args:state),patch.object(ui,'submitted',lambda *args:values),patch.object(depreciation.gate,'writable',lambda:True),patch.object(calendar,'store',side_effect=AssertionError('Preview may not store')):
            html=self.html(depreciation.formal_preview(self.request,self.asset,FormData(values)))
        self.assertIn('20-01-2027',html);self.assertIn('25-12-2026',html);self.assertIn('data-activation-ready="1"',html)

    def test_financial_actions_require_profile_and_applicable_balances(self):
        h=dict(id=self.asset,saldo=dict(akui_aktif=1,utang=0,dp=100),tiba=date(2026,12,1),proof_choices=[('proof',)],profile_ready=True)
        html=purchase.formal_purchase_actions(h,True);links=[a.get('href','')for t,a in Tags(html).tags if t=='a']
        self.assertEqual(links,[])
        h['saldo']=dict(akui_aktif=1,utang=100,dp=25);html=purchase.formal_purchase_actions(h,True);links=[a.get('href','')for t,a in Tags(html).tags if t=='a']
        self.assertTrue(any('/form/alokasi'in x for x in links));self.assertTrue(any('/form/bayar'in x for x in links));self.assertFalse(any('/form/dp'in x for x in links))
        h['profile_ready']=False;self.assertFalse(any(t=='a'for t,a in Tags(purchase.formal_purchase_actions(h,True)).tags))
    def test_plain_plan_is_not_a_new_active_schedule_and_unknown_worker_is_honest(self):
        self.assertIn('sudah tersimpan',depreciation.formal_activation_hold(dict(plan={'id':'plan'})))
        html=ui.automation_panel(dict(status='belum_aktif',label='Belum diaktifkan',tanggal_berikutnya=None,worker=dict(label='Belum ada laporan Sistem yang terverifikasi')))
        self.assertIn('Belum diaktifkan',html);self.assertNotIn('Jadwal aktif',html);self.assertIn('Belum ada laporan',html)

class ReadWindows(TestCase):
    def test_lookup_is_twenty_plus_sentinel_and_keeps_selected_outside_window(self):
        ids=[uuid4()for _ in range(21)];selected=uuid4();calls=[]
        class C:
            def execute(self,sql,args):
                calls.append((sql,args));return self
            def fetchall(self):return [(x,'Aset '+str(n))for n,x in enumerate(ids)]
            def fetchone(self):return(selected,'Aset pilihan sebelumnya')
        result=ui.lookup_choices(C(),'aset',q='Mesin',number=2,selected=str(selected),available=True)
        self.assertTrue(result['more']);self.assertEqual(len(result['items']),21);self.assertEqual(result['items'][0]['value'],str(selected))
        self.assertIn('LIMIT 21 OFFSET %s',calls[0][0]);self.assertEqual(calls[0][1],('Mesin',20));self.assertIn('NOT EXISTS',calls[0][0]);self.assertEqual(calls[1][1],(selected,))
    def test_purchase_page_requests_only_window_and_renders_ten(self):
        calls=[];records=[(uuid4(),'Mesin '+str(n),'Pemasok','pesanan','Ref '+str(n),None,date(2026,2,20),dict(aset=10000,utang=5000,akui_aktif=1))for n in range(11)]
        class C:
            def execute(self,sql,args):calls.append((sql,args));return self
            def fetchall(self):return records
        @contextmanager
        def principal(*args,**kw):yield C()
        token=list_paging._current.set(list_paging.Preferences(10,'/pembelian-aset',(('q','Mesin'),('per_page','10'),('page','2'))))
        try:
            request=SimpleNamespace(url=SimpleNamespace(path='/pembelian-aset',query='q=Mesin&per_page=10&page=2'))
            async def consume(response):
                return ''.join([chunk.decode()if isinstance(chunk,bytes)else chunk async for chunk in response.body_iterator])
            with patch('app.aset_startup65.installed',return_value=False),patch.object(purchase,'session',lambda r:('actor','company')),patch.object(purchase.web,'_session',lambda r:('actor','company')),patch.object(purchase.web,'_principal',principal),patch.object(aset_adapter62,'sql',lambda c,s:s),patch.object(purchase.web,'_page',lambda title,body,active:HTMLResponse('<main>'+body+'</main>')),patch.object(purchase.gate,'operational_ready',lambda c:True),patch.object(ui,'bind_verified',lambda c:None):
                html=asyncio.run(consume(purchase.listing(request,q='Mesin')))
        finally:list_paging._current.reset(token)
        self.assertEqual(calls[0][1],('Mesin',11,10));self.assertIn('LIMIT %s OFFSET %s',calls[0][0])
        self.assertLess(html.index('Cari aset, pemasok atau referensi'),html.index('Memuat daftar…'));self.assertLess(html.index('Memuat daftar…'),html.index('Mesin 0'))
        rows=[a for t,a in Tags(html).tags if t=='tr'and'data-transaction-row'in a];self.assertEqual(len(rows),10)
        self.assertEqual(len({a['data-row-key']for a in rows}),10);self.assertNotIn('Mesin 10',html);self.assertIn('20-02-2026',html)



class StreamContext(TestCase):
    def test_loader_rebinds_after_sync_thread_context_does_not_propagate(self):
        from starlette.concurrency import run_in_threadpool
        from app import aset_otomasi63
        ident=uuid4();active=(uuid4(),uuid4());events=[];flag=[True]
        item=dict(id=ident,nama='Mesin',nomor='AST-2026-000001',kategori='Mesin',mode='dengan',tanggal_tiba=date(2026,12,1),tanggal_siap=date(2026,12,1),capitalized=True,recognized_amount=100000000,book_value=98000000,book_verified=True,depreciated_amount=2000000)
        class C:pass
        @contextmanager
        def principal(*args,**kwargs):
            c=C();c.verified=False;events.append('open')
            try:yield c
            finally:events.append('close')
        def ready(c):c.verified=True;events.append('ready');return True
        def bind(c):
            if not c.verified:raise AssertionError('Bind must follow readiness on this connection')
            events.append('bind');ui._formal_verified.set(flag[0])
        def session(request):ui._formal_verified.set(flag[0]);return active
        def statuses(c,ids):
            self.assertTrue(c.verified);self.assertTrue(ui.formal());self.assertEqual(ids,[ident]);return{ident:dict(label='Jadwal aktif')}
        request=SimpleNamespace(url=SimpleNamespace(path='/aset-tetap',query='native=1&per_page=20'),query_params={'native':'1'})
        async def exercise():
            ui.reset_formal();response=await run_in_threadpool(register.daftar,request)
            self.assertFalse(ui.formal(),'Sync endpoint changes must not be relied on in ASGI iterator context')
            return ''.join([part.decode()if isinstance(part,bytes)else part async for part in response.body_iterator])
        token=list_paging._current.set(list_paging.Preferences(20,'/aset-tetap',(('per_page','20'),)))
        try:
            with patch.object(register,'session',session),patch.object(register.web,'_session',lambda r:active),patch.object(register.web,'_principal',principal),patch.object(register.gate,'ready',ready),patch.object(ui,'bind_verified',bind),patch.object(register.domain,'listing',lambda *args,**kw:dict(items=[item],more=False,total=1)),patch.object(aset_otomasi63,'statuses',statuses),patch.object(register.web,'_page',lambda title,body,active:HTMLResponse('<main>'+body+'</main>')):
                html=asyncio.run(exercise())
                self.assertIn('Jadwal aktif',html);self.assertIn('Rp980.000,00',html);self.assertNotIn('Belum Dimulai',html)
                flag[0]=False;legacy=asyncio.run(exercise());self.assertNotIn('Jadwal aktif',legacy)
        finally:list_paging._current.reset(token);ui.reset_formal()
        self.assertEqual(events.count('ready'),2);self.assertEqual(events.count('bind'),2)


class ActivationReplay(TestCase):
    """UI routing only. The real SQL idempotency proof remains root QA's job."""
    def setUp(self):
        from starlette.datastructures import FormData
        self.FormData=FormData;self.actor=uuid4();self.company=uuid4();self.asset=uuid4();self.source=uuid4();self.key=uuid4();self.event=uuid4();self.active=(self.actor,self.company);self.calls=[]
        self.request=SimpleNamespace(cookies={'lajur_csrf':'csrf'},query_params={})
        self.raw=dict(csrf='csrf',company=str(self.company),permintaan=str(self.key),event=str(self.event),pengakuan_id=str(self.source),mulai='07-12-2026',metode='garis_lurus',umur_bulan='12',residu='0',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Aktivasi pilihan pengguna')
        _,payload=calendar.parse(FormData(self.raw),'mulai')
        self.row=(self.event,self.asset,'mulai',self.actor,dict(aset=str(self.asset),aksi='mulai',data=payload))
        outer=self
        class C:
            def execute(self,sql,args):
                outer.calls.append(('receipt',sql,args))
                if 'FROM lajur.audit_rencana_susut_kandidat'not in sql:raise AssertionError('Unexpected UI query')
                self.args=args;return self
            def fetchone(self):return outer.row if self.args==(outer.company,outer.key)else None
        self.c=C()
        @contextmanager
        def principal(*args,**kw):yield self.c
        self.patches=[patch.object(depreciation.web,'_principal',principal),patch.object(ui,'submitted',lambda data,request,active:dict(data.multi_items())),patch.object(depreciation,'formal_editor',lambda request,active,asset,state,action,**kw:HTMLResponse(kw.get('error',''),status_code=kw.get('status',200))),patch.object(depreciation.gate,'writable',lambda:True)]
        for item in self.patches:item.start()
    def tearDown(self):
        for item in reversed(self.patches):item.stop()
        ui.reset_formal()
    def send(self,change=None,active=None):
        return depreciation.formal_save(self.request,active or self.active,self.asset,'mulai',self.FormData(self.raw|(change or{})))
    def test_exact_retry_reaches_public_sql_without_rejecting_existing_plan(self):
        with patch.object(depreciation,'formal_state',side_effect=AssertionError('Exact retry must not require mutable plan')),patch.object(calendar,'preview',side_effect=AssertionError('No new activation preview for exact retry')),patch.object(calendar,'store',return_value=self.event)as store:
            response=self.send()
        self.assertEqual(response.status_code,303);self.assertEqual(response.headers['location'],depreciation.base(self.asset));store.assert_called_once()
        self.assertEqual(store.call_args.args[2]['permintaan'],str(self.key));self.assertEqual(self.calls[0][2],(self.company,self.key))
    def test_mutated_body_event_or_actor_does_not_reach_writer(self):
        cases=[({'residu':'1'},None),({'event':str(uuid4())},None),({},(uuid4(),self.company))]
        for change,active in cases:
            with self.subTest(change=change,actor=active),patch.object(calendar,'store',side_effect=AssertionError('Conflicting request cannot call writer')):
                self.assertEqual(self.send(change,active).status_code,409)
    def test_new_key_still_runs_new_activation_hold(self):
        with patch.object(depreciation,'formal_state',return_value=dict(sources=[],plan={'id':'existing'})),patch.object(calendar,'store',side_effect=AssertionError('New key cannot duplicate existing plan')):
            self.assertEqual(self.send(dict(permintaan=str(uuid4()))).status_code,422)
    def test_known_receipt_is_not_a_python_authorization_bypass(self):
        with patch.object(calendar,'store',side_effect=calendar.Invalid('SQL refuses current authority'))as store:
            self.assertEqual(self.send().status_code,409)
        store.assert_called_once()
    def test_known_retry_keeps_write_switch_authoritative(self):
        with patch.object(depreciation.gate,'writable',lambda:False),patch.object(calendar,'store',side_effect=AssertionError('Write switch is off')):
            self.assertEqual(self.send().status_code,503)


if __name__=='__main__':main()
