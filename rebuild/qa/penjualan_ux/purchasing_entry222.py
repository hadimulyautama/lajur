"""Additional genuine-runner UI delta for the Purchasing entry; synthetic GETs only."""
import json,os
from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import urlsplit
from render_fixtures import ACTOR,COMPANY

@contextmanager
def identity_fixture():
    class Rows:
        def execute(self,*args,**kwargs):return self
        def fetchone(self):return('Perusahaan Contoh','qa@example.invalid',1)
    yield Rows()

async def verify(browser,root,origin,pages,checks,errors,blocked):
    assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
    from app import web,frontend_assets,header_navigasi as header,persediaan_gate,aset_gate62,purchase_entry221 as entry
    previous=dict(pages)
    try:
        for asset in(True,False):
            with patch.object(persediaan_gate,'enabled',return_value=True),patch.object(aset_gate62,'enabled',return_value=asset),patch.object(web,'_posting_enabled',return_value=True),patch.object(web.db,'identitas',identity_fixture),patch.object(frontend_assets,'configured_root',return_value=root/'dist'):
                frontend_assets.artifact.cache_clear()
                choices=entry.options()
                with header.page_context('/pembelian'):
                    source=web._page('Pembelian',entry.render((ACTOR,COMPANY),choices),(ACTOR,COMPANY)).body
                expected=[r['href']for r in choices]
                destinations={}
                needs={'inventory':'Karung kemasan untuk stok','fixed_asset':'Mesin penggilingan baru untuk pemakaian jangka panjang','expense':'Servis mesin rutin; invoice contoh belum dibayar'}
                for row in choices:
                    note='Tujuan ini Biaya umum. Jalur invoice jasa belum dibayar belum terbukti.'if row['id']=='expense'else'Fixture kebutuhan; tidak ada transaksi dicatat.'
                    with header.page_context(urlsplit(row['href']).path):
                        destinations[row['href']]=web._page(row['label'],'<p>DATA CONTOH · BUKAN HASIL INTEGRASI TRANSAKSI</p><p data-entry-example>'+needs[row['id']]+'</p><p>'+note+'</p><a href="/pembelian" data-entry-fixture-back>Kembali ke Pembelian</a>',(ACTOR,COMPANY)).body
            pages['/pembelian']=source
            for width in(1366,375,390):
                context=await browser.new_context(viewport=dict(width=width,height=920),is_mobile=width<500,has_touch=width<500,service_workers='block')
                async def guard(route,request):
                    u=urlsplit(request.url)
                    if u.scheme+'://'+u.netloc!=origin or request.method!='GET':
                        blocked.append('entry222 '+request.method+' '+u.path);await route.abort();return
                    target=u.path+('?' + u.query if u.query else'')
                    if target in destinations:
                        await route.fulfill(status=200,body=destinations[target],content_type='text/html; charset=utf-8');return
                    await route.continue_()
                await context.route('**/*',guard)
                page=await context.new_page();page.on('pageerror',lambda e:errors.append('entry222 '+str(e)))
                try:
                    await page.goto(origin+'/pembelian',wait_until='domcontentloaded')
                    links=page.locator('#lajur-purchase-entry .entry-card')
                    await page.locator('#lajur-purchase-entry .lajur-page-title').wait_for(state='attached')
                    assert await links.count()==len(expected)
                    assert[await links.nth(i).get_attribute('href')for i in range(len(expected))]==expected
                    assert await page.locator('#main-navigation a[href="/pembelian"]').count()==1
                    assert await page.locator('#main-navigation a[href="/pembelian-aset"]').count()==0
                    assert await page.locator('#main-navigation a[href="/aset-tetap"]').count()==int(asset)
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                    assert(await page.locator('#lajur-purchase-entry .lajur-page-title').bounding_box())['width']<=1
                    for i in range(len(expected)):
                        box=await links.nth(i).bounding_box();assert box['height']>=44 and box['width']>=44
                    await page.screenshot(path=str(root/('entry222-'+str(width)+'-'+('asset-on'if asset else'asset-off')+'.png')),full_page=True)
                    checks.append(dict(case='entry222-compiled-real-shell',width=width,asset_enabled=asset,categories=len(expected),status='PASS_SYNTHETIC_UI_ONLY'))
                    for i,target in enumerate(expected):
                        link=page.locator('#lajur-purchase-entry a[href="'+target+'"]')
                        if width<500:await link.tap()
                        else:await link.focus();await page.keyboard.press('Enter')
                        await page.locator('[data-entry-example]').wait_for(state='visible')
                        assert urlsplit(page.url).path==urlsplit(target).path
                        assert urlsplit(page.url).query==urlsplit(target).query
                        if target=='/pembelian-aset':
                            assert await page.locator('#main-navigation a[href="/pembelian"][aria-current="page"]').count()==1
                        await page.locator('[data-entry-fixture-back]').click()
                        await page.locator('#lajur-purchase-entry .lajur-page-title').wait_for(state='attached')
                        assert await links.count()==len(expected)
                    checks.append(dict(case='entry222-native-link-and-back',width=width,asset_enabled=asset,targets=expected,status='PASS_SYNTHETIC_DESTINATIONS_ONLY'))
                finally:await context.close()
            # No-JavaScript uses the actual server fallback, not a recreated frontend.
            context=await browser.new_context(viewport=dict(width=390,height=920),java_script_enabled=False,service_workers='block')
            try:
                await context.route('**/*',guard);page=await context.new_page()
                await page.goto(origin+'/pembelian',wait_until='domcontentloaded')
                assert[await a.get_attribute('href')for a in await page.locator('#lajur-purchase-entry a.entry-card').all()]==expected
                assert await page.locator('#lajur-purchase-entry h1,#lajur-purchase-entry h2').count()==0
                checks.append(dict(case='entry222-actual-nojs-fallback',asset_enabled=asset,status='PASS_SYNTHETIC_UI_ONLY'))
            finally:await context.close()
        await verify_direct_entry223(browser,root,origin,pages,checks,errors,blocked)
    finally:
        pages.clear();pages.update(previous);frontend_assets.artifact.cache_clear()


async def verify_direct_entry223(browser,root,origin,pages,checks,errors,blocked):
    """Existing invoice URL only; no financial form or DB-posting proof."""
    assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
    from app import web,pengadaan67_ui as view,pembelian_gate,persediaan_gate,aset_gate62,header_navigasi as header
    from urllib.parse import parse_qs
    cases=[(tab,width,True)for tab in('penawaran','pemesanan')for width in(1366,375,390)]
    cases.extend([('penawaran',1366,False),('penawaran',375,False)])
    for tab,width,writable in cases:
        kind='penawaran'if tab=='penawaran'else'pesanan'
        source='/pembelian?tab='+tab
        with patch.object(pembelian_gate,'writable',return_value=writable),patch.object(persediaan_gate,'enabled',return_value=True),patch.object(aset_gate62,'enabled',return_value=True),patch.object(web,'_posting_enabled',return_value=True),patch.object(web.db,'identitas',identity_fixture):
            with header.page_context('/pembelian'):
                body=web._page('Pembelian',view.STYLE+view.nav(tab)+view.listing_actions(kind),(ACTOR,COMPANY)).body
                destination=web._page('Tagihan Pembelian','<p data-direct-example>DATA CONTOH — tujuan URL Tagihan existing, bukan bukti penyimpanan transaksi.</p><a href="'+source+'" data-direct-back>Kembali</a>',(ACTOR,COMPANY)).body
        context=await browser.new_context(viewport=dict(width=width,height=920),is_mobile=width<500,has_touch=width<500,service_workers='block')
        async def guard(route,request):
            u=urlsplit(request.url)
            if u.scheme+'://'+u.netloc!=origin or request.method!='GET':
                blocked.append('direct223 '+request.method+' '+u.path);await route.abort();return
            if u.path=='/pembelian'and parse_qs(u.query)=={'tab':[tab]}:
                await route.fulfill(status=200,body=body,content_type='text/html; charset=utf-8');return
            if u.path=='/pembelian/tagihan/baru'and not u.query:
                await route.fulfill(status=200,body=destination,content_type='text/html; charset=utf-8');return
            await route.continue_()
        await context.route('**/*',guard)
        page=await context.new_page();page.on('pageerror',lambda e:errors.append('direct223 '+str(e)))
        try:
            await page.goto(origin+source,wait_until='domcontentloaded')
            action=page.locator('.actions a[href="/pembelian/tagihan/baru"]')
            assert await action.count()==int(writable)
            assert await page.locator('.actions a[href="/pembelian/baru?jenis='+kind+'"]').count()==1
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
            if writable:
                assert(await action.inner_text()).strip()=='Pembelian Langsung'
                if width<500:await action.tap()
                else:await action.focus();await page.keyboard.press('Enter')
                await page.locator('[data-direct-example]').wait_for(state='visible')
                assert urlsplit(page.url).path=='/pembelian/tagihan/baru'and not urlsplit(page.url).query
                await page.locator('[data-direct-back]').click()
                await page.locator('.actions a[href="/pembelian/tagihan/baru"]').wait_for(state='visible')
                assert parse_qs(urlsplit(page.url).query)=={'tab':[tab]}
            await page.screenshot(path=str(root/('direct223-'+tab+'-'+str(width)+'-'+str(int(writable))+'.png')),full_page=True)
            checks.append(dict(case='direct223-existing-invoice-route',tab=tab,width=width,writable=writable,status='PASS_SYNTHETIC_LINK_ONLY'))
        finally:await context.close()
