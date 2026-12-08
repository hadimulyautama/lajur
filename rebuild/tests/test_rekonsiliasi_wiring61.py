import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contextlib import contextmanager
from datetime import date
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from uuid import uuid4
from fastapi import HTTPException
from app import rekonsiliasi_bank_web as router,kas_bank_web as cash,header_navigasi as nav,rekonsiliasi_bank_tampilan as view,list_paging as paging

class Wiring61(unittest.TestCase):
    def test_write_flag_is_not_injected_from_qa_app_state(self):
        request=SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(matching_writes=True)))
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'1','LAJUR_REKONSILIASI_BANK_ENABLED':'0'}),patch.object(router.web,'_session',return_value=('actor','tenant','session')):
            self.assertEqual(router.session(request),('actor','tenant','session'))
            with self.assertRaises(HTTPException)as e:router.session(request,write=True)
            self.assertEqual(e.exception.status_code,503)
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'1','LAJUR_REKONSILIASI_BANK_ENABLED':'1'}),patch.object(router.web,'_session',return_value=('actor','tenant','session')):
            self.assertEqual(router.session(request,write=True),('actor','tenant','session'))
    def test_each_principal_requires_complete_reader_on_that_connection(self):
        connection=Mock();used=[]
        @contextmanager
        def real(s,**kwargs):
            used.append((s,kwargs));yield connection
        with patch.object(router.web,'_principal',side_effect=real),patch.object(router.gate,'installed',return_value=True),patch.object(router.gate,'ready',return_value=True)as check:
            with router.principal('bound',read_snapshot=True)as c:self.assertIs(c,connection)
            check.assert_called_once_with(connection)
            self.assertEqual(used,[('bound',{'read_snapshot':True})])
        for present,ready,status in((False,False,404),(True,False,503)):
            with patch.object(router.web,'_principal',side_effect=real),patch.object(router.gate,'installed',return_value=present),patch.object(router.gate,'ready',return_value=ready):
                with self.assertRaises(HTTPException)as e:
                    with router.principal('bound'):self.fail('Partial reader yielded connection')
                self.assertEqual(e.exception.status_code,status)
    def test_account_entry_and_actual_status_not_inferred_from_posting(self):
        ident=uuid4()
        with patch.dict(os.environ,{'LAJUR_BUKU_BESAR_ENABLED':'1'}):
            html=cash._ringkasan([('1130','Bank <uji>',True,10000)],[(ident,date(2026,12,7),'Terposting','1130',10000,0,1)],reconciliation=True,statuses={(ident,1):'perlu_tinjau'})
        self.assertIn('/kas-bank/1130/rekonsiliasi',html)
        self.assertIn('Bank &lt;uji&gt;',html)
        self.assertIn('Perlu tinjau sumber</a>',html)
        self.assertNotIn('Rekonsiliasi belum diverifikasi:',html)
        self.assertNotIn('method="post"',html)
    def test_evidence_pager_uses_shared_append_contract_and_preserves_filters(self):
        base='/kas-bank/1130/rekonsiliasi'
        token=paging._current.set(paging.Preferences(10,base,(('sisi','jurnal'),('status','sebagian'),('per_page','10'))))
        try:
            html=view.render(dict(akun='1130',nama='Bank',aktif=True,revisi=0,side='jurnal',status='sebagian',page=1,size=10,more=True,rows=[]),prototype=False)
            self.assertIn('data-list-paging data-list-key="page"',html)
            self.assertIn('data-list-size="10"',html)
            self.assertIn('sisi=jurnal&amp;status=sebagian&amp;history_page=1&amp;per_page=10&amp;page=2',html)
            self.assertIn('class="page-link"',html)
        finally:paging._current.reset(token)
    def test_breadcrumb_actual_ancestors_and_dates(self):
        ident=uuid4();base='/kas-bank/1130/rekonsiliasi'
        self.assertEqual(nav.route(base)[1],[('/kas-bank','Kas & Bank'),('','Rekonsiliasi Bank')])
        self.assertEqual(nav.route(base+'/bukti/'+str(ident))[1][-2:],[(base,'Rekonsiliasi Bank'),('','Rincian Bukti Bank')])
        text=router.choice_label(dict(jumlah_minor=10000,urutan=None,referensi='Bank',tanggal=date(2026,12,7),deskripsi='Bukti',sisa=10000))
        self.assertTrue(text.startswith('07-12-2026'))
        self.assertNotIn('2026-12-07',text)

if __name__=='__main__':unittest.main()
