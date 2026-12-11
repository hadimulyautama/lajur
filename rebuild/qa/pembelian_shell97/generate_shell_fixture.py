"""Regenerate/check the committed synthetic server markup used by real React tests."""
import json,sys,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_shell import ROOT,nav,FLAGS
with patch.dict(os.environ,FLAGS):
 value=json.dumps({name:nav.shell(stage)for name,stage in [('receiving','penerimaan'),('purchasing','retur')]},ensure_ascii=False,indent=2)+'\n'
target=ROOT/'frontend/src/purchasing/fixtures/server-shell.json'
if '--check'in sys.argv:
 assert target.read_text()==value,'SSR fixture differs; regenerate before using acceptance evidence'
 print('PASS: committed synthetic shell fixture matches current renderer.')
else:target.write_text(value)
