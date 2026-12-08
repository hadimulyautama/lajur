"""Execute actual safe-GET navigation function: keep list context, reject secrets/origins."""
import sys,json,shutil,subprocess,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import header_navigasi as h
class Context(unittest.TestCase):
 def test_actual_js_keeps_ledger_and_contact_context_but_never_security_inputs(self):
  node=shutil.which('node');self.assertIsNotNone(node,'Official targeted checks need installed Node')
  source=h.SCRIPT
  start=source.index(" const roots=[");end=source.index(" const key='lajur.navigation.v1:",start)
  fragment=source[start:end]
  cases=[
   ['/buku-besar?mode=expanded&akun=5600&halaman=2&baris=3&baris_per_page=10&rincian=5600&kosong=1&awal=2026-11-01&akhir=2026-12-07',True],
   ['/kontak?tipe=pemasok&status=aktif&grup=Cabang&page=2&per_page=10',True],
   ['/biaya?q=Kartu70&penerima=10000000-0000-0000-0000-000000000001&urut=jumlah_desc&page=2&per_page=10',True],
   ['/biaya?csrf=secret&request_key=secret&password=secret&company=companyA',False],
   ['/biaya?company=companyB',False],
   ['https://other.invalid/biaya',False],
   ['https://user:password@fixture.invalid/biaya',False],
   ['/biaya%2fapi/export',False],
   ['/kontak/ekspor',False],
  ]
  # The actual historical deny list spells export/ekspor, never assume a new one.
  script="const location={origin:'https://fixture.invalid'},main={dataset:{company:'companyA'}};"+fragment+'\nconst input='+json.dumps(cases)+';console.log(JSON.stringify(input.map(([url])=>safe(url))));'
  done=subprocess.run([node,'-e',script],capture_output=True,text=True,check=True)
  result=json.loads(done.stdout)
  for index in range(3):self.assertEqual(result[index],cases[index][0])
  self.assertEqual(result[3],'/biaya?company=companyA')
  for index in range(4,len(cases)):self.assertIsNone(result[index],cases[index][0])
 def test_purchasing_tab_and_filters_survive_actual_navigation_sanitizer(self):
  node=shutil.which('node');self.assertIsNotNone(node)
  start=h.SCRIPT.index(" const roots=[");end=h.SCRIPT.index(" const key='lajur.navigation.v1:",start)
  urls=['/pembelian?tab=pemesanan&q=Gabah&status=tercatat&page=2&per_page=10','/pembelian?tab=penawaran&per_page=50','/pembelian-aset/dokumen/10000000-0000-0000-0000-000000000001?tab=tagihan','/pembelian?tab=pemesanan&csrf=secret&company=companyA']
  js="const location={origin:'https://fixture.invalid'},main={dataset:{company:'companyA'}};"+h.SCRIPT[start:end]+'\nconsole.log(JSON.stringify('+json.dumps(urls)+'.map(url=>safe(url))));'
  actual=json.loads(subprocess.run([node,'-e',js],capture_output=True,text=True,check=True).stdout)
  self.assertEqual(actual[:3],urls[:3]);self.assertEqual(actual[3],'/pembelian?tab=pemesanan&company=companyA')
if __name__=='__main__':unittest.main()
