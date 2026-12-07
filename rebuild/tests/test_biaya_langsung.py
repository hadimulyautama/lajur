"""Boundary cases for ephemeral UI hints and revoked preview access."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import json
import sys
import unittest
from urllib.parse import urlencode
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dokumen_biaya_draf_web as screen, web
from app.dokumen_biaya import DokumenTidakValid
from app.dokumen_biaya_form import baca_form,pembayaran_ui,susun_item,susun_pembayaran
from test_dokumen_biaya import item


class DirectTests(unittest.TestCase):
    def test_ui_hints_never_replace_payment_truth_or_enter_sql_item(self):
        rows=[item(),item(mode_bayar='terutang',akun_kas='',jatuh_tempo='2026-07-20')]
        ui=pembayaran_ui(None,rows)
        self.assertEqual([r['custom'] for r in ui['rows']],[False,True])
        form=dict(nomor='',tanggal='2026-07-12',referensi='',csrf='x',company=str(uuid4()),request_key=str(uuid4()),revisi='0',aksi='simpan_langsung',ui_pembayaran=json.dumps(dict(ui,later=True)))
        for i,row in enumerate(rows,1):
            form.update({f'item[{i}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
        values,context=baca_form(urlencode(form).encode())
        self.assertEqual(values['items'],rows)
        self.assertNotIn('ui_pembayaran',values)
        self.assertEqual(context['aksi'],'simpan_langsung')
        self.assertEqual(pembayaran_ui('[]',rows),ui)
        self.assertEqual(pembayaran_ui('['*1200+'0'+']'*1200,rows),ui)
        self.assertEqual(pembayaran_ui(json.dumps({'later':True,'rows':[]}),rows),ui)

    def test_remove_copy_add_keep_metadata_bound_to_the_right_item(self):
        rows=[item(),item(mode_bayar='terutang',akun_kas='',jatuh_tempo='2026-07-20')]
        ui=pembayaran_ui(None,rows)
        copied,_=susun_item(dict(items=rows),'salin:2')
        next_ui=susun_pembayaran(ui,'salin:2',rows)
        self.assertEqual(copied['items'][2]['jatuh_tempo'],'2026-07-20')
        self.assertNotIn('jumlah',copied['items'][2])
        self.assertEqual(next_ui['rows'][2],ui['rows'][1])
        trimmed=susun_pembayaran(next_ui,'hapus:1',copied['items'])
        self.assertEqual(trimmed['rows'],[ui['rows'][1],ui['rows'][1]])
        added=susun_pembayaran(trimmed,'tambah',copied['items'][1:])
        self.assertEqual(added['rows'][-1],dict(custom=False,cash='',due=''))

    def test_preview_revocation_discards_computed_html(self):
        session=(uuid4(),uuid4(),'csrf')
        with patch.object(screen,'_identity',return_value=(session,0,uuid4(),session[1])), \
             patch.object(web,'_principal',side_effect=[nullcontext('snapshot'),HTTPException(403,'revoked')]), \
             patch.object(screen.dokumen_biaya_preview,'hitung',return_value=('result','labels')), \
             patch.object(screen,'_preview_period'), \
             patch.object(screen.dokumen_biaya_preview,'inline',return_value='PRIVATE COMPUTED HTML'):
            with self.assertRaises(HTTPException) as error:
                screen._preview_unsaved(SimpleNamespace(),{},dict(aksi='periksa'))
            self.assertEqual(error.exception.status_code,403)

    def test_preview_gives_actionable_item_error_without_rendering_untrusted_html(self):
        session=(uuid4(),uuid4(),'csrf')
        with patch.object(screen,'_identity',return_value=(session,0,uuid4(),session[1])), \
             patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext('snapshot')), \
             patch.object(screen,'_ref',return_value=session), \
             patch.object(screen.dokumen_biaya_preview,'hitung',side_effect=DokumenTidakValid('Item 2: pilih rekening pembayaran.')):
            result=screen._preview_unsaved(SimpleNamespace(),{},dict(aksi='periksa'))
            data=json.loads(result.body)
            self.assertEqual(result.status_code,422)
            self.assertEqual(data['message'],'Item 2: pilih rekening pembayaran.')
            self.assertEqual(data['html'],'')

    def test_preview_company_change_discards_computed_html(self):
        session=(uuid4(),uuid4(),'csrf')
        with patch.object(screen,'_identity',return_value=(session,0,uuid4(),session[1])), \
             patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext('snapshot')), \
             patch.object(screen,'_ref',return_value=(session[0],uuid4(),'csrf')), \
             patch.object(screen.dokumen_biaya_preview,'hitung',return_value=('result','labels')), \
             patch.object(screen,'_preview_period'), \
             patch.object(screen.dokumen_biaya_preview,'inline',return_value='PRIVATE COMPUTED HTML'):
            with self.assertRaises(HTTPException) as error:
                screen._preview_unsaved(SimpleNamespace(),{},dict(aksi='periksa'))
            self.assertEqual(error.exception.status_code,409)

if __name__=='__main__':unittest.main()
