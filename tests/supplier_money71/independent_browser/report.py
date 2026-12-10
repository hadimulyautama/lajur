import json,hashlib
from pathlib import Path
from read_only import snapshot,public
from browser_runtime import FOLDER,ROOT
folder=FOLDER/'browser';out=folder/'qa-independent-financial-final.json';assert not out.exists()
receipts={p.parent.name:json.loads(p.read_text())for p in folder.glob('qa-independent-*/receipt.json')}
base=json.loads((folder/'qa-independent-baseline.json').read_text());final=snapshot();assert final['gl']==base['snapshot']['gl']and final['stock']==base['snapshot']['stock']and final['assets']==base['snapshot']['assets']and final['journals']==92
assert snapshot('b')==base['tenant_b'];owned=[];commands=[]
for name,r in receipts.items():
 assert r['all_owned_browser_resources_closed']and not r['external_requests']and not r['blocked_requests']and not r['page_errors']
 if name.startswith('qa-independent-layout')or name.startswith('qa-independent-tenant'):assert not any(h['method']=='POST'and h['path'].startswith('/api/')for h in r['http'])
 for line in (folder/name/'rpc.jsonl').read_text().splitlines():
  h=json.loads(line)
  if h.get('phase')=='HTTP_OBSERVED'and h['method']=='POST'and h['path'].endswith('/commands'):
   assert h['status']==201;commands.append(dict(name=name,request_id=h['request_body']['request_id'],action=h['request_body']['action'],kind=h['request_body']['kind'],receipt=h['response']))
 if r.get('owned_documents'):owned+=r['owned_documents']
owned+=['4d8084a8-1920-4590-9138-ba99008e2bbf'];assert len(set(owned))==4;assert len(commands)==14 and len({c['request_id']for c in commands})==14
for doc in owned:assert public('detail',id=doc)['summary']['status']=='deleted'
runtime=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text())
result=dict(status='PASS_INDEPENDENT_BROWSER_FINANCIAL_TARGETED',runtime_source_sha256=runtime['source_sha256'],financial_schema=runtime['module'],database=runtime['database'],browser='Chromium '+receipts['qa-independent-financial-390']['browser_version'],viewports=[1366,390],pass_cases=['normal application login and company selection','filled refund form cancellation causes no writes at both widths','goods DP refund Rp1000, correction Rp800 to another cash account, traced deletion','two asset invoices paid Rp1000 each through one payment parent, corrected allocation to Rp500/Rp1000, account changed, parent reversed','remaining DP, per-invoice AP and canonical GL reconcile after each state','refund history 3 versions/4 journals; bulk history 4 versions/6 journals','all 20 added audit journals balanced; final GL equals initial','no stock or asset register change','tenant B cannot read A documents by direct detail route; API404, no edit/delete actions','tenant B unchanged throughout A QA','list/detail at 390/1366 have no page horizontal overflow'],not_tested=['hosted Beta, user browser or real transactions','WebKit/Safari/Firefox','refund DP asset source through browser','explicit replay/concurrent HTTP commands or induced unknown response recovery','locked period through browser','screen reader audit'],owned_documents=sorted(set(owned)),commands=commands,initial_journals=72,final=final,financial_balances_restored=True,workers_enabled=False,all_browser_resources_closed=True,findings=[dict(severity='P2_TRIAGE',issue='DP picker number changes after preview',before='UMP-2026-000001',after='PB-2026-000007',financial_effect='Same goods_order advance event; no allocation or balance mismatch',evidence=['qa-independent-initial-read/receipt.json','qa-independent-financial-390/refund-create-before.png'])],harness_corrections=[dict(name='201 is successful create/update/delete ACK',preserved_successful_refund='4d8084a8-1920-4590-9138-ba99008e2bbf',repeated_create=False),dict(name='Public detail filter per_page20; initial harness used100',application_bug=False),dict(name='Discovery selected DP option before opening next field; no financial command sent',application_bug=False)])
out.write_text(json.dumps(result,indent=2)+'\n')
md='''# QA independen browser finansial pemasok 0071

PASS untuk cakupan terarah pada runtime fixture asli, bukan mock atau Beta.

- Runtime source SHA256: `{sha}`; schema finansial `{schema}`.
- Database disposabel: `{db}`. Network none, worker mati, TLS verify-full. Pembacaan saldo memakai role aplikasi A/B asli dan transaksi READ ONLY; tanpa owner/SET ROLE/GRANT.
- Browser: {browser}; viewport 1366×900 dan 390×844.

| Kasus | Status | Bukti |
|---|---|---|
| Batal form refund terisi tanpa mutasi | PASS kedua lebar | snapshot before/after_cancel dalam receipt financial |
| Refund DP barang Rp1.000 → Ubah Rp800 + pindah rekening → Hapus QA | PASS kedua lebar | financial-1366 + resume1; financial-390 |
| Bayar dua tagihan aset Rp1.000 masing-masing → koreksi alokasi Rp500/Rp1.000 → pindah rekening → Hapus parent QA | PASS kedua lebar | bulk-1366; financial-390 |
| Sisa DP/AP, GL, histori dan jurnal seimbang | PASS | final JSON dan receipt per langkah |
| B mencoba detail dua dokumen A | PASS API404, tanpa aksi Ubah/Hapus | tenant-b-390 |
| Daftar/detail tanpa overflow halaman | PASS 1366/390 | layout-readonly-* |
| Hosted, WebKit/Safari, refund DP aset via browser | BELUM DIUJI | tidak diklaim |
| Replay/concurrency, cutoff dan recovery respons tak pasti via browser | BELUM DIUJI | gunakan bukti terpisah pemilik bila ada |

Empat parent QA baru dibalik melalui UI milik sendiri; fakta audit dipertahankan. 14 command unik, seluruhnya ACK201. Jurnal 72→92 (20 jurnal audit baru seimbang), saldo GL akhir sama baseline; sumber DP/tagihan tidak diubah atau dihapus. Sisa tagihan setelah pembalikan kembali, stok/register aset tetap; tenant B tidak berubah. Semua browser/proxy milik QA ditutup.

P2 untuk keputusan integrator: nomor DP pada picker `UMP-2026-000001` berubah menjadi `PB-2026-000007` setelah preview. Event DP tetap sama dan saldo benar, tetapi identitas yang terlihat kurang konsisten. Bukti discovery receipt dan screenshot refund-create-before. QA tidak memperbaiki aplikasi.

Dua penghentian harness terdokumentasi: status 201 semula diasersi200 setelah refund berhasil; dilanjutkan lewat receipt dokumen sama tanpa POST ulang. Sesudah pembalikan refund, read detail semula memakai per_page100 dan ditolak sesuai kontrak20; diperbaiki hanya helper QA. Discovery awal juga tidak mengosongkan popup sebelum berpindah field; belum ada command finansial.

Rujukan mesin: [qa-independent-financial-final.json](qa-independent-financial-final.json). Semua screenshot dan rpc.jsonl ada pada direktori qa-independent-*; auth/cookie/password tidak disalin ke laporan.
'''.format(sha=runtime['source_sha256'],schema=runtime['module'][1],db=runtime['database'],browser=result['browser'])
(folder/'qa-independent-financial-report.md').write_text(md)
print(json.dumps(dict(status=result['status'],commands=len(commands),journals_added=20,browser=result['browser'],reports=[str(out.relative_to(ROOT)),'docs/qa/paket-pemasok-lot71/browser/qa-independent-financial-report.md'])))
