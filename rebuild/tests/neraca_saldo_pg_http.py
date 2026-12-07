"""Synthetic entry-point rehearsal. Actual integrated runtime source; synthetic database only."""
from pathlib import Path
import csv, io, json, time, threading
from unittest.mock import patch
from contextlib import ExitStack
from fastapi.testclient import TestClient
from app import neraca_saldo as domain, neraca_saldo_web as ui, db, web, list_paging
from app.main import app
import neraca_saldo_fixture as fixture

OUT=Path(__file__).resolve().parents[2]/'evidence/ns71'
QUERY=fixture.QUERY+'&nol=1&company='+str(fixture.TA)

def get(client,query=QUERY,k='a',path=ui.BASE):
    return client.get(path+'?'+query,headers={'Cookie':'lajur_session='+fixture.TOKENS[k]} if k else {})

def run(browser=False):
    checks=[];calls=[]
    with fixture.cluster() as connect,ExitStack() as stack:
        fixture.seed(connect)
        with connect(fixture.OWNER,autocommit=True) as c:
            for n in range(105):
                c.execute("INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal) VALUES (%s,%s,%s,'aset','debit')",(fixture.TA,f'Z{n:03}',f'Akun sintetis {n:03}'))
            before=fixture.census(c)
        stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect(fixture.IDENTITY)))
        stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
        stack.enter_context(patch.object(web,'_posting_enabled',return_value=True))
        stack.enter_context(patch.object(web,'_settings',return_value=('127.0.0.1:58769','fixture-only')))
        actual=domain.read_page
        def observed(c,p,page=1,per_page=20):
            assert c.execute("SELECT current_setting('transaction_isolation'),current_setting('transaction_read_only')").fetchone()==('repeatable read','on')
            result=actual(c,p,page,per_page)
            full=domain.read(c,p)
            assert result.totals==full.totals and result.count==len(full.rows)
            assert result.rows==full.rows[(result.page-1)*per_page:result.page*per_page]
            assert len(result.rows)<=per_page
            calls.append({'requested_page':page,'page':result.page,'size':per_page,'returned':len(result.rows),'count':result.count,'totals':result.totals})
            return result
        stack.enter_context(patch.object(domain,'read_page',side_effect=observed))
        client=TestClient(app,base_url='http://127.0.0.1:58769')  # No lifespan: recurring writers never start.
        r=get(client);assert r.status_code==200 and calls[-1]['size']==20 and calls[-1]['returned']==20,r.text[:1000]
        assert 'data-list-size="20"' in r.text and 'dari 111 akun' in r.text
        assert 'set-cookie' not in r.headers
        assert r.headers['cache-control']=='no-store'
        checks.append('default 20; 111 authorized accounts; no cross-company preference cookie')
        for size in (10,20,50,100):
            pages=(111+size-1)//size
            for page in (1,pages,999):
                r=get(client,QUERY+f'&per_page={size}&page={page}')
                assert r.status_code==200 and calls[-1]['page']==min(page,pages)
                assert calls[-1]['totals']==(1200,1200,1240,1240,1380,1380)
                assert 'Kas B' not in r.text
            checks.append(f'{size}: first/last/out-of-range page; exact full-period totals')
        for size in ('0','-1','50000','all','abc'):
            r=get(client,QUERY+'&per_page='+size);assert r.status_code==200 and calls[-1]['size']==20
        for extra in ('&page=0','&page=-1','&page=100001','&page=2&page=3','&per_page=10&per_page=20','&alien=1'):
            prior=len(calls);r=get(client,QUERY+extra);assert r.status_code==422 and len(calls)==prior
        checks.append('invalid sizes safely default 20; malformed/duplicate page and filters fail before report query')
        for key,status in ((None,401),('v',403),('n',403)):
            prior=len(calls);r=get(client,k=key);assert r.status_code==status and len(calls)==prior
        r=get(client,fixture.QUERY+'&company='+str(fixture.TB));assert r.status_code==422
        r=get(client,fixture.QUERY,k='b');assert r.status_code==200 and 'Kas B' in r.text and 'Kas A' not in r.text
        checks.append('anonymous/viewer/no-company/foreign-company denied; tenant B isolated')
        r=get(client,QUERY,path=ui.BASE+'.csv');assert r.status_code==200 and r.headers['cache-control']=='no-store'
        rows=list(csv.reader(io.StringIO(r.text.lstrip('\ufeff'))));assert len(rows)==113 and rows[-1][0]=='Total seluruh akun'
        assert rows[-1][2:]==['12.00','12.00','12.40','12.40','13.80','13.80']
        assert rows[-2][0]=='Z104'
        (OUT/'full-report.csv').write_bytes(r.content)
        checks.append('CSV: all 111 accounts + full six totals despite page size 20')
        name=ui.preference_cookie((fixture.UA,fixture.TA,'fixture'))
        other=ui.preference_cookie((fixture.UB,fixture.TB,'fixture'))
        assert name!=other
        pref_headers={'Cookie':'lajur_session='+fixture.TOKENS['a']+'; '+name+'=50'}
        r=client.get(ui.BASE+'?'+QUERY,headers=pref_headers);assert calls[-1]['size']==50
        r=client.get(ui.BASE+'?'+QUERY+'&per_page=10',headers=pref_headers);assert calls[-1]['size']==10
        assert name+'=10' in r.headers['set-cookie'] and 'Secure' in r.headers['set-cookie'] and 'HttpOnly' in r.headers['set-cookie']
        r=client.get(ui.BASE+'?'+fixture.QUERY,headers={'Cookie':'lajur_session='+fixture.TOKENS['b']+'; '+name+'=50'});assert calls[-1]['size']==20
        checks.append('URL overrides saved size; size cookie scoped by actor/company/report; other company defaults 20')
        # Empty, below/exact/above each page boundary, under tenant A principal.
        with web._principal((fixture.UA,fixture.TA,'fixture'),read_snapshot=True) as c:
            from datetime import date
            empty=domain.read_page(c,domain.Period(date(1900,1,1),date(1900,1,1)),1,20)
            assert (empty.count,empty.rows,empty.totals)==(0,(),(0,0,0,0,0,0))
        for count in (0,1,9,10,11,19,20,21,49,50,51,99,100,101):
            with connect(fixture.OWNER,autocommit=True) as c:
                c.execute("UPDATE lajur.rekening SET aktif=false WHERE perusahaan_id=%s",(fixture.TA,))
                c.execute("UPDATE lajur.rekening SET aktif=true WHERE perusahaan_id=%s AND kode IN (SELECT kode FROM lajur.rekening WHERE perusahaan_id=%s ORDER BY kode LIMIT %s)",(fixture.TA,fixture.TA,count))
            for size in (10,20,50,100):
                with web._principal((fixture.UA,fixture.TA,'fixture'),read_snapshot=True) as c:
                    r=domain.read_page(c,domain.Period(date(1900,1,1),date(1900,1,1),True),2,size)
                    assert r.count==count and len(r.rows)==min(size,max(0,count-(r.page-1)*size))
        with connect(fixture.OWNER,autocommit=True) as c:c.execute("UPDATE lajur.rekening SET aktif=(kode<>'510') WHERE perusahaan_id=%s",(fixture.TA,))
        checks.append('empty + below/exact/above every size boundary; stable code order; same read-only snapshot')
        with patch.object(domain,'read_page',side_effect=RuntimeError('synthetic failure')):
            r=get(client,QUERY+'&per_page=50&page=2');assert 'Coba lagi' in r.text and 'per_page=50&amp;page=2' in r.text and 'Rp0,00' not in r.text
        checks.append('failed read preserves filter/size/page retry, no false zero')
        if browser:
            import uvicorn
            server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=58769,lifespan='off',log_level='warning'))
            thread=threading.Thread(target=server.run,daemon=True);thread.start()
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            try:browser_checks(checks)
            finally:server.should_exit=True;thread.join(10)
        with connect(fixture.OWNER,autocommit=True) as c:
            c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s AND perusahaan_id=%s',(fixture.UA,fixture.TA))
            assert fixture.census(c)==before
        r=get(client);assert r.status_code==403 and 'Kas A' not in r.text
        r=get(client,QUERY,path=ui.BASE+'.csv');assert r.status_code==403
        checks.append('revoked access denies HTML and CSV; journals/lines/posting audit census unchanged '+str(before))
    (OUT/'route-ui-results.json').write_text(json.dumps({'checks':checks,'page_reads':calls,'shared_wiring':'actual integrated Beta70 + Neraca Saldo source; synthetic database only'},indent=2))
    print('\n'.join('PASS '+x for x in checks))

def browser_checks(checks):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        context=browser.new_context(viewport={'width':1440,'height':1000},base_url='http://127.0.0.1:58769')
        context.add_cookies([{'name':'lajur_session','value':fixture.TOKENS['a'],'url':'http://127.0.0.1:58769'}])
        page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto('/laporan/laba-rugi',wait_until='domcontentloaded')
        # The existing page's report query needs unsupported fixture facts; the sidebar remains usable.
        page.locator('#main-navigation a[href="'+ui.BASE+'"]').click()
        page.wait_for_selector('.ns-result:not(#page-scaffold .ns-result) tbody tr')
        def footer():return page.locator('main > .ns-result .list-paging')
        def rows():return page.locator('main > .ns-result tbody tr')
        assert rows().count()==5 # default period excludes unused zero accounts
        page.goto(ui.BASE+'?'+QUERY);page.wait_for_selector('main > .ns-result tbody tr')
        assert rows().count()==20
        assert footer().get_by_role('combobox').input_value()=='20'
        page.screenshot(path=str(OUT/'desktop.png'),full_page=True)
        footer().get_by_role('link',name='Berikutnya').click();page.wait_for_url('**page=2')
        assert rows().count()==20 and 'Z014' in rows().first.inner_text()
        footer().get_by_role('combobox').select_option('50');page.wait_for_url('**page=1*',wait_until='domcontentloaded');page.wait_for_function("document.querySelector('main > .ns-result .list-paging')?.dataset.listSize==='50'")
        assert rows().count()==50 and 'awal=2026-01-01' in page.url and 'nol=1' in page.url
        page.reload();page.wait_for_selector('main > .ns-result tbody tr');assert rows().count()==50
        page.go_back();page.wait_for_selector('main > .ns-result tbody tr');assert footer().get_by_role('combobox').input_value()=='20',(page.url,footer().get_by_role('combobox').input_value(),rows().count())
        page.go_forward();page.wait_for_selector('main > .ns-result tbody tr');assert footer().get_by_role('combobox').input_value()=='50'
        assert 'dari 111 akun' in footer().inner_text()
        footer().get_by_role('combobox').focus();assert footer().get_by_role('combobox').evaluate('(el)=>el===document.activeElement')
        with page.expect_download() as download:
            page.get_by_role('link',name='Unduh CSV seluruh akun').click()
        download.value.save_as(str(OUT/'browser-full-report.csv'))
        assert len(list(csv.reader((OUT/'browser-full-report.csv').read_text(encoding='utf-8-sig').splitlines())))==113
        checks.append('desktop sidebar entry, keyboard focus, next page, size reset with filters, reload, Back/Forward; CSV download all 111 accounts')
        page.set_viewport_size({'width':390,'height':844})
        page.goto(ui.BASE+'?'+QUERY+'&per_page=10');page.wait_for_selector('main > .ns-result tbody tr')
        assert rows().count()==10
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert footer().get_attribute('data-infinite-ready')=='1'
        # No next group before user scroll.
        page.wait_for_timeout(300);assert rows().count()==10
        def fail_next(route):
            from urllib.parse import urlparse,parse_qs
            query=parse_qs(urlparse(route.request.url).query)
            if query.get('page')==['2']:route.abort('failed')
            else:route.continue_()
        page.route('**/laporan/neraca-saldo?**',fail_next)
        footer().scroll_into_view_if_needed()
        footer().get_by_role('button',name='Coba muat lagi').wait_for()
        assert rows().count()==10 and 'belum dapat dimuat' in footer().inner_text()
        page.unroute('**/laporan/neraca-saldo?**',fail_next)
        footer().get_by_role('button',name='Coba muat lagi').click()
        page.wait_for_function("document.querySelectorAll('main > .ns-result tbody tr').length>10")
        assert rows().count()>=20
        assert page.locator('main > .ns-result tfoot').count()==1
        page.screenshot(path=str(OUT/'mobile.png'),full_page=True)
        assert 'dari 111 akun' in footer().inner_text()
        checks.append('mobile 390px cards, no horizontal page overflow, lazy next group only after scroll, failed group retained 10 cards and retry succeeded, one full-period footer')
        native=browser.new_context(java_script_enabled=False,viewport={'width':390,'height':844},base_url='http://127.0.0.1:58769')
        native.add_cookies([{'name':'lajur_session','value':fixture.TOKENS['a'],'url':'http://127.0.0.1:58769'}])
        fallback=native.new_page();fallback.goto(ui.BASE+'?'+QUERY+'&per_page=10')
        fallback.locator('main > .ns-result .list-paging').get_by_role('link',name='Berikutnya').click()
        fallback.wait_for_selector('main > .ns-result tbody tr')
        assert fallback.locator('main > .ns-result tbody tr').count()==10 and 'page=2' in fallback.url,(fallback.url,fallback.locator('main > .ns-result tbody tr').count())
        native.close()
        checks.append('JavaScript disabled: native mobile pagination works')
        for width,theme in ((390,'dark'),(1440,'dark')):
            page.set_viewport_size({'width':width,'height':900})
            page.evaluate("localStorage.setItem('lajur.theme.v1','dark')")
            page.goto(ui.BASE+'?'+QUERY+'&per_page=20');page.wait_for_selector('main > .ns-result tbody tr')
            assert page.locator('html').get_attribute('data-theme')==theme
            assert rows().count()==20 and page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            colors=page.locator('main > .ns-result tbody tr:first-child th').evaluate('(el)=>({color:getComputedStyle(el).color,background:getComputedStyle(el).backgroundColor})')
            assert colors['background']=='rgb(25, 43, 37)',colors
            assert colors['color']=='rgb(237, 245, 239)',colors
            page.wait_for_function("document.querySelector('main > .ns-result .list-paging [role=status]')?.textContent.includes('111')")
            page.screenshot(path=str(OUT/f'dark-{width}.png'),full_page=True)
        checks.append('390/1440 dark theme: account headers retain released theme foreground/background; 20 rows, six totals and no page overflow')
        assert not errors,errors
        checks.append('browser JavaScript: no page errors')
        browser.close()

def run_browser_only():
    import uvicorn
    checks=[]
    with fixture.cluster() as connect,ExitStack() as stack:
        fixture.seed(connect)
        with connect(fixture.OWNER,autocommit=True) as c:
            for n in range(105):c.execute("INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal) VALUES (%s,%s,%s,'aset','debit')",(fixture.TA,f'Z{n:03}',f'Akun sintetis {n:03}'))
            before=fixture.census(c)
        stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect(fixture.IDENTITY)))
        stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
        stack.enter_context(patch.object(web,'_posting_enabled',return_value=True))
        stack.enter_context(patch.object(web,'_settings',return_value=('127.0.0.1:58769','fixture-only')))
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=58769,lifespan='off',log_level='warning'))
        thread=threading.Thread(target=server.run,daemon=True);thread.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        try:browser_checks(checks)
        finally:server.should_exit=True;thread.join(10)
        with connect(fixture.OWNER,autocommit=True) as c:assert fixture.census(c)==before
    (OUT/'browser-delta-results.json').write_text(json.dumps({'checks':checks,'scope':'UI-only delta after resize/status synchronization; backend source unchanged; no 16-group rerun'},indent=2))
    print('\n'.join('PASS '+x for x in checks))

if __name__=='__main__':
    import sys
    if '--browser-only' in sys.argv:run_browser_only()
    else:run('--browser' in sys.argv)
