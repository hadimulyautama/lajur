"""An alternate spelling cannot overwrite an already-present quote field."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from starlette.datastructures import FormData
from app import penawaran as domain,penawaran_form as form
from test_penawaran_form import payload
class CanonicalItemIndex(unittest.TestCase):
 def test_leading_zero_alias_is_rejected_before_it_can_overwrite_price(self):
  original=payload()
  for name in('item.00.harga','item.00.jumlah','item.01.harga'):
   with self.subTest(name=name),self.assertRaises(domain.Invalid):form.parse(FormData([*original.items(),(name,'0')]))
 def test_rendered_canonical_index_preserves_original_price(self):
  parsed=form.parse(FormData(payload()))
  self.assertEqual(parsed['raw']['item'][0]['harga'],'100')
if __name__=='__main__':unittest.main()
