"""Posting review must be visible and non-writing before catalogue I/O."""
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dokumen_biaya_draf_web as screen, web
from app.dokumen_biaya import DokumenTidakValid
from app.dokumen_biaya_preview import hitung


class ReviewStreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_explicit_tax_treatment_fails_before_catalogue_io(self):
        class NoIO:
            def execute(self,*args):
                raise AssertionError('Validation must precede catalogue IO')
        with self.assertRaisesRegex(DokumenTidakValid, 'Item 1: pilih PPN'):
            hitung(NoIO(), {'items':[{'mode_pajak':'termasuk'}]})

    async def test_confirm_shell_precedes_catalogue_and_invalid_draft_cannot_post(self):
        active=('actor','company','csrf')
        request=SimpleNamespace(url=SimpleNamespace(path='/biaya/dokumen/test/posting'),cookies={})
        with patch.object(screen,'_ref',return_value=active), \
             patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), \
             patch.object(web,'_session',return_value=active), \
             patch.object(web,'_principal',return_value=nullcontext()), \
             patch.object(screen.removal,'receipt',return_value=None), \
             patch.object(screen,'_draft',return_value=('B-001',date(2026,5,1),'R',[],1,None)) as read, \
             patch.object(screen.dokumen_biaya_preview,'hitung',side_effect=DokumenTidakValid('Item 1: akun tidak aktif')):
            response=screen.posting_confirm(request,'test')
            first=await anext(response.body_iterator)
            self.assertIn('Total bruto',first)
            self.assertIn('<button disabled>Posting',first)
            self.assertIn('Batal',first)
            read.assert_not_called()
            second=await anext(response.body_iterator)
            self.assertIn('Item 1: akun tidak aktif',second)
            self.assertNotIn('<form',second)
            read.assert_called_once()


if __name__=='__main__':
    unittest.main()
