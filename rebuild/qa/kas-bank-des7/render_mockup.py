"""Render real synthetic read projections in the existing app shell, with a
mocked company header only. Never connects to Beta, Kledo or any database.
"""
from pathlib import Path
import json,os,sys
from unittest.mock import MagicMock,patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from app import rekonsiliasi_bank_tampilan as view,web
os.environ['LAJUR_POSTING_ENABLED']='1';os.environ['LAJUR_BUKU_BESAR_ENABLED']='1'
for side in('bank','jurnal'):
 p=Path(__file__).with_name('mockup-'+side+'.json');raw=json.loads(p.read_text())
 connection=MagicMock();connection.__enter__.return_value=connection
 connection.execute.return_value.fetchone.side_effect=[('Perusahaan sintetis A','qa@contoh.invalid'),(1,)]
 with patch.object(web.db,'identitas',return_value=connection):
  html=web._page('Rekonsiliasi Bank · Pratinjau',view.render(raw['data'],raw['history']),(raw['actor'],raw['tenant'],'fixture')).body
 p.with_suffix('.html').write_bytes(html)
print('Rendered two synthetic prototypes; no live routes or database connection')
