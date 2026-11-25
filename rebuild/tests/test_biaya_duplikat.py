"""A copy is editable input, never a copied payable/payment/ledger identity."""
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID,uuid4
import sys
import unittest
from urllib.parse import urlencode
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dokumen_biaya_duplikat as clone, dokumen_biaya_draf_web as screen, web
from app.dokumen_biaya_form import baca_form
from test_dokumen_biaya import item


def row():
    return ('BY-SUMBER',date(2026,7,12),'BUKTI-LAMA',[
        item(jumlah='100000',mode_pajak='belum_termasuk',versi_pajak=str(UUID(int=44)),kredit_ppn='masukan'),
        item(jumlah='200000',mode_bayar='terutang',akun_kas='',jatuh_tempo='2026-07-20')],8,uuid4())


class CopyTests(unittest.IsolatedAsyncioTestCase):
    async def test_copy_uses_raw_price_and_settings_but_no_billing_payment_identity(self):
        source=row();source[3][0].update(jurnal_id='never',pembayaran_id='never',sisa='1')
        actual=clone.salin_isian(source,date(2026,11,25))
        self.assertEqual((actual['nomor'],actual['tanggal'],actual['referensi']),('','2026-11-25',''))
        self.assertEqual([x['jumlah'] for x in actual['items']],['100000','200000'])
        self.assertEqual([x['mode_bayar'] for x in actual['items']],['langsung','terutang'])
        self.assertEqual(actual['items'][0]['mode_pajak'],'belum_termasuk')
        self.assertEqual(actual['items'][0]['versi_pajak'],str(UUID(int=44)))
        for item_ in actual['items']:
            self.assertEqual((item_['akun_kas'],item_['jatuh_tempo']),('',''))
            self.assertFalse({'jurnal_id','pembayaran_id','sisa'}&set(item_))
        actual['items'][0]['tag'].append('baru')
        self.assertEqual(source[3][0]['tag'],['angkut'])
        self.assertEqual(source[3][0]['akun_kas'],'1110')

    async def test_source_context_is_optional_and_never_part_of_financial_values(self):
        source=row();values=clone.salin_isian(source,date(2026,11,25))
        fields={k:v for k,v in values.items() if k!='items'}
        fields.update(csrf='csrf',company=str(uuid4()),request_key=str(uuid4()),revisi='0',aksi='periksa',salinan_dari=str(uuid4()))
        for i,item_ in enumerate(values['items'],1):
            fields.update({f'item[{i}][{k}]':','.join(v) if k=='tag' else v for k,v in item_.items()})
        decoded,context=baca_form(urlencode(fields).encode())
        self.assertEqual(decoded,values)
        self.assertEqual(context['salinan_dari'],fields['salinan_dari'])
        self.assertIsNone(clone.sumber_id('<script>alert(1)</script>'))
        self.assertIsNone(clone.sumber_id('x'*10000))
        self.assertNotIn('onclick',clone.notice(('BY-<script>',source[1],'',source[3],8,None),uuid4()))
        self.assertIn('&lt;script&gt;',clone.notice(('BY-<script>',source[1],'',source[3],8,None),uuid4()))

    async def test_shell_precedes_source_io_and_loaded_form_targets_new_identity(self):
        source,target,key=uuid4(),uuid4(),uuid4();active=(uuid4(),uuid4(),'csrf')
        request=SimpleNamespace(url=SimpleNamespace(path=f'/biaya/dokumen/{source}/duplikat',query=''),cookies={})
        with patch.object(screen,'_ref',return_value=active),patch.object(web,'_session',return_value=active), \
             patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext('snapshot')), \
             patch.object(screen,'_draft',return_value=row()) as read,patch.object(screen,'_choices',return_value={}), \
             patch.object(screen,'uuid4',side_effect=[target,key]):
            response=screen.duplikat_form(request,source)
            first=await anext(response.body_iterator);read.assert_not_called()
            self.assertIn(f'action="/biaya/dokumen/{target}"',first)
            self.assertIn('disabled',first)
            second=await anext(response.body_iterator)
            self.assertIn(f'action="/biaya/dokumen/{target}"',second)
            self.assertNotIn(f'action="/biaya/dokumen/{source}"',second)
            self.assertIn('name="revisi" value="0"',second)
            self.assertIn(f'name="request_key" value="{key}"',second)
            self.assertIn('Salinan biaya · belum disimpan',second)
            self.assertIn('BY-SUMBER',second)
            self.assertNotIn('BUKTI-LAMA',second)
            read.assert_called_once_with('snapshot',source)

    async def test_native_form_rechecks_access_after_resolving_source_notice(self):
        active=(uuid4(),uuid4(),'csrf');source=uuid4();request=SimpleNamespace(cookies={})
        values=clone.salin_isian(row(),date(2026,11,25))
        context=dict(aksi='cari',salinan_dari=str(source))
        with patch.object(screen,'_identity',return_value=(active,0,uuid4(),active[1])), \
             patch.object(web,'_principal',side_effect=[nullcontext('snapshot'),HTTPException(403,'revoked')]), \
             patch.object(screen,'_choices',return_value={}),patch.object(screen,'_draft',return_value=row()), \
             patch.object(web,'_page') as page:
            with self.assertRaises(HTTPException) as error:
                screen._ubah(request,uuid4(),values,context)
            self.assertEqual(error.exception.status_code,403);page.assert_not_called()

    async def test_native_form_company_switch_discards_resolved_source_notice(self):
        active=(uuid4(),uuid4(),'csrf');request=SimpleNamespace(cookies={})
        values=clone.salin_isian(row(),date(2026,11,25))
        context=dict(aksi='cari',salinan_dari=str(uuid4()))
        with patch.object(screen,'_identity',return_value=(active,0,uuid4(),active[1])), \
             patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext('snapshot')), \
             patch.object(screen,'_choices',return_value={}),patch.object(screen,'_draft',return_value=row()), \
             patch.object(screen,'_ref',return_value=(active[0],uuid4(),'csrf')),patch.object(web,'_page') as page:
            with self.assertRaises(HTTPException) as error:
                screen._ubah(request,uuid4(),values,context)
            self.assertEqual(error.exception.status_code,409);page.assert_not_called()

    async def test_foreign_or_missing_source_never_renders_loaded_copy(self):
        active=(uuid4(),uuid4(),'csrf');request=SimpleNamespace(url=SimpleNamespace(path='/copy',query=''),cookies={})
        with patch.object(screen,'_ref',return_value=active),patch.object(web,'_session',return_value=active), \
             patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext('snapshot')), \
             patch.object(screen,'_draft',return_value=None),patch.object(screen,'_choices') as choices:
            response=screen.duplikat_form(request,uuid4());await anext(response.body_iterator)
            second=await anext(response.body_iterator)
            self.assertIn('Dokumen sumber tidak tersedia',second)
            self.assertNotIn('<form',second)
            choices.assert_not_called()

if __name__=='__main__':unittest.main()
