"""Owned Actions Chromium + loopback preview fixture. No auth relay or database."""
from __future__ import annotations
import contextlib,hashlib,json,mimetypes,os,secrets,shutil,socket,subprocess,sys,tempfile,threading,traceback
from datetime import date
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'rebuild'))
BASE='bdec949afa284abf0ef1252e6ca4910fc0de30f1'
COMPANY='10000000-1111-4111-8111-111111111111'
ACTOR='20000000-1111-4111-8111-111111111111'
PAGE='/tutup-buku/pratinjau'
API='/api/v1/accounting/closing-preview'
report={'base':BASE,'scope':'Exact production React bundle/common shell; synthetic API responses, not native auth or DB','full_ci':False,'checks':[],'profiles':[]}
def check(name,ok,**data):
    assert ok,name
    report['checks'].append(dict(name=name,status='PASS',**data));print('PASS '+name,flush=True)
def scope():
    assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
    assert os.environ.get('BROWSER_QA_SCOPE')=='LOOPBACK_SYNTHETIC_PREVIEW_ONLY'
    assert not any(k.startswith(('LAJUR_','RAILWAY_'))for k in os.environ)
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
    assert event['base']['sha']==BASE and event['head']['repo']['full_name']=='hadimulyautama/lajur'
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==event['head']['sha']
    changed=set(subprocess.check_output(['git','diff','--name-only',BASE,'HEAD'],cwd=ROOT,text=True).splitlines())
    assert changed=={'.github/workflows/closing-preview-browser104.yml','rebuild/qa/closing_preview104/browser.py','rebuild/app/closing_preview_web.py','rebuild/tests/test_closing_preview_ingress.py'}
    out=Path(os.environ['BROWSER_OUT']).resolve();assert out.parent==Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='closing-preview104-browser'and not out.exists()
    chrome=Path(os.environ['CHROME_BIN']).resolve();assert chrome.is_file()and os.access(chrome,os.X_OK)
    assert(ROOT/'frontend/dist/.vite/manifest.json').is_file()
    return out,chrome
class Cursor:
    def __init__(self,row):self.row=row
    def fetchone(self):return self.row
class ShellConnection:
    def __enter__(self):return self
    def __exit__(self,*_):pass
    def execute(self,query,params=None):
        if query.startswith('SELECT c.nama,u.email'):return Cursor(('Perusahaan Contoh','operator@contoh.invalid'))
        if query.startswith('SELECT count(*) FROM lajur.keanggotaan'):return Cursor((1,))
        raise AssertionError('Unexpected fixture shell query')
def page_html():
    from app import web,frontend_assets,closing_preview_web,receiving_api
    from starlette.requests import Request
    frontend_assets.artifact.cache_clear()
    active=(ACTOR,COMPANY,'synthetic')
    with patch.dict(os.environ,{'LAJUR_CLOSING_PREVIEW_ENABLED':'1','LAJUR_FRONTEND_DIST':str(ROOT/'frontend/dist')}),patch.object(web.db,'identitas',return_value=ShellConnection()),patch.object(web,'_session',return_value=active),patch.object(receiving_api,'resolve'):
        # Execute the actual page composition. Auth and DB are separate native proofs.
        response=closing_preview_web.page(Request({'type':'http','method':'GET','path':PAGE,'headers':[]}))
        assert response.headers['Cache-Control']=='no-store'
        return response.body
class FixtureHandler(BaseHTTPRequestHandler):
    html=b'';requests=[]
    def log_message(self,*_):pass
    def do_POST(self):self.send_error(405)
    def do_GET(self):
        path=urlsplit(self.path).path;self.requests.append(path)
        if path==PAGE:body=self.html;mime='text/html; charset=utf-8'
        elif path.startswith('/static/lajur/assets/'):
            relative=path.removeprefix('/static/lajur/');file=(ROOT/'frontend/dist'/relative).resolve()
            if not file.is_relative_to((ROOT/'frontend/dist/assets').resolve())or file.suffix not in ['.js','.css']or not file.is_file():self.send_error(404);return
            body=file.read_bytes();mime='text/javascript'if file.suffix=='.js'else'text/css'
        else:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; object-src 'none'; form-action 'none'; frame-src 'none'")
        self.end_headers();self.wfile.write(body)
def snapshot(params,mode,state):
    month=params.get('period',['2026-12'])[0];page=int(params.get('page',['1'])[0]);account=int(params.get('account_page',['1'])[0]);size=int(params.get('per_page',['20'])[0]);assert size in[10,20,50,100]
    total=0 if mode=='empty'else 21 if mode in['paging','changed']else 3
    if mode=='changed'and page>1:state['changed']=True
    fingerprint=('b'if state.get('changed')else'a')*64
    amount='999999999999999999999'if mode=='long'else str(total*10000)
    all_rows=[dict(company_id=COMPANY,module='prepaid41',document_id=f'{n+1:08x}-1111-4111-8111-111111111111',version=1,ordinal=1,book_date=month+'-20',label=f'BDM-{month}-{n+1}',last_kind='gagal',reason='Periode terkunci; percobaan dalam cooldown',journal_id=None,journal_valid=False,amount_minor='5000',expected_minor='5000',attempted_at=month+'-20T23:58:30+07:00')for n in range(total)]
    names=['Kas sintetis','Aset dibayar di muka']
    if mode=='long':names[1]='Rincian akun sangat panjang '+('SpesifikasiTanpaPemisah'*16)
    accounts=[]if not total else[dict(code='1110',name=names[0],category='aset',opening_minor='0',debit_minor='0',credit_minor=amount,ending_minor='-'+amount),dict(code='1400',name=names[1],category='aset',opening_minor='0',debit_minor=amount,credit_minor='0',ending_minor=amount)]
    response=dict(snapshot=dict(company_id=COMPANY if mode!='company'else'30000000-1111-4111-8111-111111111111',**{'from':month+'-01','to':month+'-31'if month.endswith('12')else month+'-30'},cutoff=month+'-31'if month.endswith('12')else month+'-30',server_business_day='2026-12-31',page=page,account_page=account,per_page=size,journal_count=total,invalid_journal_count=0,total_accounts=len(accounts),total_outstanding=total,inactive_plan_count=0,opening_minor='0',debit_minor=amount,credit_minor=amount,ending_minor='0',snapshot_fingerprint=fingerprint,accounts=accounts[(account-1)*size:account*size],outstanding=all_rows[(page-1)*size:page*size]),classification=dict(operational_verified=0,structural_verified=0,unresolved=total,revision=None,state='UNRESOLVED'),closing_available=False,assessment='preview_only',timezone='Asia/Jakarta',limitations=['Pratinjau baca-saja; tidak mengunci periode.'])
    return response

def main():
    out,chrome=scope();out.mkdir();private=Path(tempfile.mkdtemp(prefix='closing104-browser-'));server=None;thread=None;browser=None
    report.update(head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),browser=subprocess.check_output([str(chrome),'--version'],text=True).strip(),native_proofs_reused=[48946466964,48947266973],writes=0,blocked_external=[])
    from playwright.sync_api import sync_playwright,expect
    try:
        FixtureHandler.html=page_html();server=ThreadingHTTPServer(('127.0.0.1',0),FixtureHandler);port=server.server_address[1];origin=f'http://127.0.0.1:{port}'
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        with patch.dict(os.environ,{'TMPDIR':str(private)}),sync_playwright()as pw:
            browser=pw.chromium.launch(executable_path=str(chrome),headless=True,chromium_sandbox=True,args=['--disable-background-networking','--no-first-run','--disable-extensions'])
            for width in[1366,390]:
                for mode in['normal','long','retry','forbidden','empty','company','paging','changed']:
                    if mode=='changed'and width>760:continue
                    context=browser.new_context(viewport={'width':width,'height':900 if width>760 else 844},is_mobile=width<760,has_touch=width<760,service_workers='block')
                    state={'snapshots':0,'calls':[]};errors=[];page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
                    def route(r):
                        url=urlsplit(r.request.url)
                        if not r.request.url.startswith(origin+'/'):
                            report['blocked_external'].append(url.scheme+'://'+url.netloc);r.abort();return
                        if r.request.method!='GET':report['writes']+=1;r.fulfill(status=405,body='No writes');return
                        if url.path==API+'/bootstrap':
                            if mode=='forbidden':r.fulfill(status=403,json={'message':'Akses tidak tersedia'});return
                            r.fulfill(json=dict(company_id=COMPANY,company_name='Perusahaan Contoh',today='2026-12-31',capabilities={'read':True,'write':False}));return
                        if url.path==API+'/snapshot':
                            state['snapshots']+=1;params=parse_qs(url.query);state['calls'].append(params)
                            if mode=='retry'and state['snapshots']==1:r.fulfill(status=503,json={'message':'Fixture unavailable'});return
                            assert r.request.headers.get('x-lajur-company')==COMPANY
                            r.fulfill(json=snapshot(params,mode,state));return
                        r.continue_()
                    context.route('**/*',route)
                    try:
                        start=origin+PAGE+'?period=2026-12'+('&per_page=10'if mode in['paging','changed']else'')
                        page.goto(start,wait_until='domcontentloaded')
                        if mode=='forbidden':
                            expect(page.get_by_role('alert')).to_be_visible();assert state['snapshots']==0
                            check(f'{width}/{mode}/no-data',page.locator('.closing-obligations li').count()==0)
                        elif mode=='company':
                            expect(page.get_by_role('alert')).to_be_visible();check(f'{width}/{mode}/no-stale-company',page.locator('.closing-obligations li').count()==0)
                        else:
                            expect(page.get_by_role('heading',name='Pratinjau Tutup Buku',exact=True)).to_be_visible()
                            expect(page.get_by_label('Periode',exact=True)).to_have_value('2026-12')
                            if mode=='retry':
                                expect(page.get_by_role('alert')).to_be_visible();page.get_by_role('button',name='Coba lagi',exact=True).click()
                            if mode=='empty':expect(page.get_by_text('Tidak ada kejadian belum selesai',exact=False)).to_be_visible()
                            else:expect(page.locator('.closing-obligations>li').first).to_be_visible()
                            if mode in['normal','long','retry']:
                                check(f'{width}/{mode}/canonical-held',page.locator('.closing-obligations>li').count()==3)
                                page.get_by_role('tab',name='Saldo kanonis').click()
                                expect(page.locator('.closing-account-table'if width>760 else'.closing-account-cards')).to_be_visible()
                                check(f'{width}/{mode}/actual-account-layout',not page.locator('.closing-account-cards'if width>760 else'.closing-account-table').is_visible())
                                if mode=='normal':
                                    page.screenshot(path=str(out/f'{width}-light.png'),full_page=True)
                                    page.locator('#theme-toggle').click();expect(page.locator('html')).to_have_attribute('data-theme','dark')
                                    check(f'{width}/normal/theme-switch',page.locator('#theme-toggle').get_attribute('aria-checked')=='true')
                                    # Native month controls contain multiple Tab segments; test the actual next filter.
                                    page.get_by_role('button',name='Lihat pratinjau',exact=True).focus();page.keyboard.press('Tab')
                                    expect(page.locator('#closing-size')).to_be_focused();page.keyboard.press('Shift+Tab')
                                    check(f'{width}/normal/keyboard-focus',page.get_by_role('button',name='Lihat pratinjau',exact=True).evaluate('(e)=>document.activeElement===e'))
                                    page.screenshot(path=str(out/f'{width}-dark.png'),full_page=True)
                            elif mode=='paging':
                                if width>760:
                                    expect(page.locator('.closing-obligations>li')).to_have_count(10);page.get_by_role('button',name='Berikutnya',exact=True).click();expect(page.locator('.closing-obligations>li')).to_have_count(10)
                                    page.go_back();expect(page.get_by_label('Tampilkan',exact=True)).to_have_value('10');expect(page.locator('.closing-obligations>li')).to_have_count(10)
                                else:
                                    page.locator('.closing-pagination').scroll_into_view_if_needed();expect(page.locator('.closing-obligations>li')).to_have_count(20)
                                    page.locator('.closing-pagination').scroll_into_view_if_needed();expect(page.locator('.closing-obligations>li')).to_have_count(21)
                                    links=page.locator('.closing-obligations a').evaluate_all('(rows)=>rows.map(r=>r.getAttribute("href"))');assert len(set(links))==21
                                check(f'{width}/paging/server-sized',all(int(c['per_page'][0])==10 for c in state['calls']))
                            elif mode=='changed':
                                page.locator('.closing-pagination').scroll_into_view_if_needed();expect(page.get_by_text('Data berubah saat halaman berikut dimuat.',exact=False)).to_be_visible()
                                check(f'{width}/changed/no-mixed-snapshot',page.locator('.closing-obligations>li').count()==0)
                                page.get_by_role('button',name='Muat ulang',exact=True).click();expect(page.locator('.closing-obligations>li').first).to_be_visible()
                            check(f'{width}/{mode}/no-write-actions',page.get_by_role('button',name='Tutup periode',exact=True).count()==0 and report['writes']==0)
                        geometry=page.evaluate('({viewport:innerWidth,document:document.documentElement.scrollWidth,main:document.querySelector("#main-content").getBoundingClientRect().toJSON()})')
                        check(f'{width}/{mode}/no-document-overflow',geometry['document']<=geometry['viewport']+1,geometry=geometry)
                        check(f'{width}/{mode}/no-js-error',not errors)
                        report['profiles'].append(dict(width=width,mode=mode,status='PASS',api_calls=len(state['calls']),native_auth=False))
                    except Exception as e:
                        report['profiles'].append(dict(width=width,mode=mode,status='FAIL',failure_type=type(e).__name__,message=str(e)[:1000]))
                        page.screenshot(path=str(out/f'{width}-{mode}-failed.png'),full_page=True)
                        traceback.print_exc()
                    finally:context.close()
            assert all(p['status']=='PASS'for p in report['profiles']),'Some browser profiles failed; inspect per-profile evidence'
            check('no-external-application-requests',not report['blocked_external'])
            browser.close();browser=None
        report['status']='VERIFIED_BROWSER_FIXTURE_ONLY'
    except BaseException as e:
        report.update(status='FAILED',failure_type=type(e).__name__);traceback.print_exc();raise
    finally:
        if browser is not None:
            try:browser.close()
            except Exception:pass
        if server is not None:server.shutdown();server.server_close()
        if thread is not None:thread.join(timeout=3)
        shutil.rmtree(private)
        closed=True
        if server is not None:
            with socket.socket()as probe:closed=probe.connect_ex(('127.0.0.1',port))!=0
        report['cleanup']={'http_listener_closed':closed,'server_thread_stopped':thread is None or not thread.is_alive(),'private_profile_removed':not private.exists(),'database_started':False}
        (out/'browser.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
