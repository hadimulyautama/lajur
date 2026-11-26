"""Review binding, bounded decimal input and the actual correction route entry."""
import asyncio
from contextlib import nullcontext
from copy import deepcopy
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode
from unittest.mock import Mock,patch
from uuid import UUID,uuid4
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from fastapi.responses import HTMLResponse,JSONResponse
from app import faktur_koreksi_web as correction,faktur_jasa_web as base


def form():
    data=dict(csrf='synthetic',company=str(uuid4()),key=str(uuid4()),rev='1',aksi='periksa',akar=str(uuid4()),fingerprint='a'*64,
              master='',tinjauan='',catatan='',pelanggan=str(uuid4()),tanggal='2026-07-01',jatuh_tempo='31-07-2026',ref='Bukti',q='')
    data.update({'item[1][jasa]':str(uuid4())+'|1','item[1][qty]':'1','item[1][harga]':'1000000','item[1][mode_ppn]':'tanpa','item[1][versi_ppn]':''})
    return data


class ReviewContract(unittest.TestCase):
    def test_day_month_year_normalizes_without_losing_raw_invalid_editor_input(self):
        fields=form();root,values,customer,day,due,note=correction.parsed(fields)
        self.assertEqual(due,date(2026,7,31));self.assertEqual(values['jatuh_tempo'],'2026-07-31')
        fields.update(pelanggan='',jatuh_tempo='');fields['item[1][harga]']='123456'
        raw=correction.editor_values(fields)
        with self.assertRaises(ValueError):correction.parsed(fields)
        self.assertEqual(raw['items'][0]['harga'],'123456');self.assertEqual(raw['jatuh_tempo'],'')
        with self.assertRaises(ValueError):correction.editor_values(dict(fields,salinan_dari=str(uuid4())))

    def test_hmac_binds_session_root_source_request_master_and_all_financial_input(self):
        fields=form();root,values,*_=correction.parsed(fields)
        active=(uuid4(),uuid4(),b'synthetic-session-A');ident,key=uuid4(),uuid4()
        args=[active,ident,key,root,'a'*64,'b'*64,1,values,'Catatan']
        with patch.object(correction.web,'_settings',return_value=('host',b'synthetic-review-secret')):
            token=correction.signature(*args)
            changed=[]
            for index,replacement in[(0,(active[0],active[1],b'session-B')),(0,(uuid4(),active[1],active[2])),(0,(active[0],uuid4(),active[2])),
                (1,uuid4()),(2,uuid4()),(3,uuid4()),(4,'c'*64),(5,'d'*64),(6,2),(8,'Catatan lain')]:
                other=list(args);other[index]=replacement;changed.append(other)
            for field in('pelanggan','tanggal','jatuh_tempo','ref'):
                other=deepcopy(args);other[7][field]+='x';changed.append(other)
            for field in('produk','rev','qty','harga','mode_ppn','versi_ppn'):
                other=deepcopy(args);other[7]['items'][0][field]+='x';changed.append(other)
            self.assertTrue(all(correction.signature(*other)!=token for other in changed))

    def test_extreme_exponent_is_rejected_before_calculator_or_database(self):
        fields=form();_,values,*_=correction.parsed(fields)
        values['items'][0]['qty']='1e1000000000'
        row=(uuid4(),'FJ-SYN',uuid4(),'Contoh',date(2026,7,1),date(2026,7,31),'',[],[{'nilai':1}],1,uuid4(),1,1)
        conn=Mock()
        with patch.object(correction.base,'ppn_enabled',return_value=True),patch.object(correction,'estimate',side_effect=AssertionError('Calculator must not receive exponent')):
            with self.assertRaisesRegex(ValueError,'tanpa notasi eksponen'):correction.proposal(conn,dict(row=row),values)
        conn.execute.assert_not_called()

    def test_tax_pause_covers_source_even_when_proposal_removes_tax(self):
        fields=form();_,values,*_=correction.parsed(fields)
        row=(uuid4(),'FJ-SYN',uuid4(),'Contoh',date(2026,7,1),date(2026,7,31),'',
             [dict(mode_ppn='belum_termasuk',versi_ppn=str(uuid4()))],[dict(nilai=111,ppn=11,data_ppn={'nominal':12})],1,uuid4(),111,111)
        conn=Mock()
        with patch.object(correction.base,'ppn_enabled',return_value=False),patch.object(correction,'estimate',side_effect=AssertionError('Paused tax cannot be recomputed')):
            with self.assertRaisesRegex(ValueError,'PPN Jual sedang dijeda'):correction.proposal(conn,dict(row=row),values)
        conn.execute.assert_not_called()

    def test_specific_form_post_is_not_captured_by_legacy_generic_task(self):
        app=FastAPI();app.include_router(base.router);app.include_router(correction.router)
        fields=form();ident=uuid4()
        with patch.object(correction,'process',side_effect=lambda request,invoice,data,json_only:JSONResponse(dict(handler='correction',invoice=str(invoice),action=data['aksi']))):
            client=TestClient(app)
            for action in('periksa','simpan','cari','tambah','hapus:1'):
                response=client.post(correction.path(ident),content=urlencode(dict(fields,aksi=action)),headers={'Content-Type':'application/x-www-form-urlencoded'})
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()['handler'],'correction')

    def test_40_rows_fit_215_fields_and_one_extra_is_rejected_by_body_parser(self):
        fields=form()
        for i in range(2,41):
            fields.update({f'item[{i}][{key}]':fields[f'item[1][{key}]'] for key in('jasa','qty','harga','mode_ppn','versi_ppn')})
        self.assertEqual(len(fields),215)
        def request(values):
            async def stream():yield urlencode(values).encode()
            return SimpleNamespace(headers={'content-type':'application/x-www-form-urlencoded'},stream=stream)
        parsed=asyncio.run(base.data(request(fields),max_fields=215))
        self.assertEqual(len(correction.editor_values(parsed)['items']),40)
        with self.assertRaises(HTTPException) as error:asyncio.run(base.data(request(dict(fields,extra='x')),max_fields=215))
        self.assertEqual(error.exception.status_code,422)

    def test_blank_customer_and_due_keep_other_edits_for_search_and_invalid_review(self):
        fields=form();ident=uuid4();root=UUID(fields['akar'])
        fields.update(pelanggan='',jatuh_tempo='',ref='Referensi operator')
        fields['item[1][harga]']='123456'
        row=(ident,'FJ-SYN',uuid4(),'Pelanggan sumber',date(2026,7,1),date(2026,7,31),'Sumber',
             [{'produk':str(uuid4()),'rev':'1','qty':'1','harga':'100'}],[{'nama':'Jasa','nilai':10000}],1,uuid4(),10000,10000)
        data=dict(row=row,meta=dict(root=root,number='FJ-SYN',version=1),fp='a'*64)
        active=(uuid4(),uuid4(),b'session');conn=Mock();request=SimpleNamespace(cookies={})
        with patch.object(correction.base,'_auth',return_value=(active,1,uuid4())), \
             patch.object(correction.gate,'enabled',return_value=True),patch.object(correction,'fresh'), \
             patch.object(correction.web,'_principal',side_effect=lambda *a,**k:nullcontext(conn)), \
             patch.object(correction,'plan',return_value=data),patch.object(correction.base,'choices',return_value=([],[],[])), \
             patch.object(correction.base,'ppn_enabled',return_value=True), \
             patch.object(correction.web,'_company_hidden',return_value=''), \
             patch.object(correction.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)):
            for action,wanted in [('cari',200),('periksa',422)]:
                response=correction.process(request,ident,dict(fields,aksi=action),False)
                self.assertEqual(response.status_code,wanted)
                html=response.body.decode();self.assertIn('value="123456"',html);self.assertIn('Referensi operator',html)
                self.assertIn('name="jatuh_tempo" type="text" value=""',html)
        conn.execute.assert_not_called()

    def test_terminal_recovery_escapes_invalid_date_in_retained_proposal(self):
        fields=form();fields['jatuh_tempo']='<img src=x onerror=alert(1)>'
        active=(uuid4(),uuid4(),b'session');ident=uuid4();conn=Mock();request=SimpleNamespace(cookies={})
        with patch.object(correction.base,'_auth',return_value=(active,1,uuid4())), \
             patch.object(correction.gate,'enabled',return_value=True),patch.object(correction,'fresh'), \
             patch.object(correction.web,'_principal',side_effect=lambda *a,**k:nullcontext(conn)), \
             patch.object(correction,'plan',side_effect=ValueError('Faktur sudah memiliki penerimaan')), \
             patch.object(correction.base,'choices',return_value=([],[],[])), \
             patch.object(correction.lineage,'info',return_value=dict(latest=ident)), \
             patch.object(correction.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)):
            response=correction.process(request,ident,fields,False)
        html=response.body.decode()
        self.assertEqual(response.status_code,422);self.assertNotIn('<img',html)
        self.assertIn('&lt;img',html);conn.execute.assert_not_called()


if __name__=='__main__':unittest.main()
