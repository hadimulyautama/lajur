"""Read-only application delta after explicit fixture-only ephemeral cert pin."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
# Load unique helper first; Client imports old sibling helper paths.
import importlib.util
s=importlib.util.spec_from_file_location('correction73_browser_pinned',Path(__file__).with_name('browser_runtime.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
from client import Client
c=Client();F=ROOT/'docs/qa/payment_correction73';source=json.loads((F/'SEALED-v4-FIRST-LIFECYCLE.json').read_text());out=F/'BROWSER-SPKI-READONLY.json';assert not out.exists()
before=c.image();results=[]
for width in(1366,390):
 with m.Browser('browser-spki-readonly-'+str(width),width=width)as b:
  b.login();b.goto(source['source']['source_path']+'?bayar_page=1&per_page=20#riwayat-pembayaran');b.page.get_by_role('heading',name='Riwayat pembayaran',exact=True).wait_for()
  assert b.page.locator('body').inner_text().find('Dihapus')>=0
  b.page.screenshot(path=str(b.out/'invoice.png'),full_page=True)
  assert b.page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  b.rep.update(status='PASS_READONLY_PINNED_FIXTURE_TLS');b.save()
 # Inspect after closing so transport cleanup errors cannot be hidden.
 assert not b.rep['proxy_errors'],b.rep['proxy_errors']
 assert not any(b.rep[k]for k in('page_errors','external_requests','websockets','blocked_requests'))
 assert not any(x.get('method')=='POST'and x.get('path','').startswith('/api/v1/')for x in b.rep['http'])
 assert c.image()==before;results.append(dict(width=width,receipt=str((b.out/'receipt.json').relative_to(ROOT)),proxy_errors=0,business_posts=0))
r=dict(status='PASS_READONLY_DESKTOP_MOBILE_EXACT_FIXTURE_SPKI',results=results,before=before,after=c.image(),production_release_build='PENDING',limits=['Synthetic Chromium only','Does not claim hosted TLS or WebKit','Earlier unpinned transport warnings remain recorded']);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],screens=2,business_posts=0)))
