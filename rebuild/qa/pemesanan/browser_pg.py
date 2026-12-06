"""Order44 user journeys through the shared strict Chromium/ASGI/TLS fixture.

No copied proxy policy, mocked session, direct business SQL write, external
origin, worker startup, or hosted transaction. Database inspection is read-only
through the shared runner's fixed commercial-module callback.
"""
import re
from uuid import UUID
from qa.penawaran.browser_pg import ORIGIN, need, run as commercial_run

BASE = '/penjualan/pemesanan'
QUOTE = '/penjualan/penawaran'


def run(base, passwords, companies, products, customers, out):
    return commercial_run(base, passwords, companies, products, customers, out,
                          module='pemesanan', flow=_flow)


def _flow(page, context, who, company, width, theme, customers, products,
          passwords, editor, ready, metrics, read_document, pictures, report):
    def stable_preview(amount):
        page.wait_for_function('''expected=>{const f=document.querySelector('form[data-quote-editor][data-loading="0"]');return !!f&&/^[0-9a-f]{64}$/.test(f.elements.namedItem('fingerprint')?.value||'')&&f.querySelector('[data-quote-impact]')?.textContent.includes(expected)}''', arg=amount)

    def overview():
        page.evaluate('''()=>{document.activeElement?.blur();document.querySelector('.workspace')?.scrollTo({top:0,left:0,behavior:'instant'});window.scrollTo({top:0,left:0,behavior:'instant'})}''')

    def submit(form):
        action = form.get_attribute('action')
        with page.expect_response(lambda response: response.url == ORIGIN + action and response.request.method == 'POST') as response:
            form.locator('[data-quote-save]').click()
        return response.value.status

    def form_identity(form):
        return UUID(form.get_attribute('action').rsplit('/', 1)[1])

    def create_line(form, index, quantity, price, description):
        prefix = 'item.' + str(index) + '.'
        form.locator('[name="' + prefix + 'produk"]').select_option(str(products[who]))
        form.locator('[name="' + prefix + 'jumlah"]').fill(quantity)
        form.locator('[name="' + prefix + 'harga"]').fill(price)
        form.locator('[name="' + prefix + 'deskripsi"]').fill(description)

    # Login and company selection use the real application endpoints and cookies.
    response = page.goto(ORIGIN + BASE)
    need(response.status == 401, 'Signed-out order access was not denied')
    page.goto(ORIGIN + '/login')
    page.get_by_label('Email', exact=True).fill('admin-' + who + '@contoh.invalid')
    page.get_by_label('Kata sandi', exact=True).fill(passwords[3 if who == 'a' else 4])
    page.get_by_role('button', name='Masuk ke Lajur', exact=True).click()
    page.wait_for_url(ORIGIN + '/draf')
    cookies = {cookie['name']: cookie for cookie in context.cookies()}
    for name in ('lajur_session', 'lajur_csrf'):
        need(name in cookies and cookies[name]['secure'] and cookies[name]['httpOnly'] and cookies[name]['sameSite'] == 'Strict', 'Authentication cookie attributes lost')
    need('lajur_login_csrf' not in cookies, 'Expired login cookie remained')
    page.goto(ORIGIN + '/perusahaan')
    page.get_by_label('Perusahaan', exact=True).select_option(str(company))
    page.get_by_role('button', name='Masuk ke perusahaan', exact=True).click()
    page.wait_for_url(ORIGIN + '/draf')
    page.goto(ORIGIN + BASE); ready(); metrics('order-list-after-real-login-company')

    count_before = read_document(who, None)
    page.get_by_role('link', name='Tambah Pemesanan', exact=True).click()
    cancelled = editor()
    cancelled.locator('[name=referensi]').fill('Dibatalkan tanpa simpan')
    cancelled.locator('[data-quote-cancel]').click(); ready()
    need(read_document(who, None) == count_before, 'Opening/Cancel allocated an order')

    # Two paired lines, server-side invalid input, retained fields, one Save.
    page.get_by_role('link', name='Tambah Pemesanan', exact=True).click()
    form = editor()
    form.locator('[name=pelanggan]').select_option(str(customers[who]))
    form.locator('[name=tanggal]').fill('06-12-2026')
    reference = 'PS-BROWSER-' + str(width) + '-' + theme
    form.locator('[name=referensi]').fill(reference)
    form.locator('[name=pesan]').fill('Pesan dua baris\nTidak berubah saat validasi')
    create_line(form, 0, '0', '100', 'Bahan contoh pertama')
    form.locator('[data-quote-add]').click()
    need(form.locator('[data-quote-row]').count() == 2, 'Live editor Add-row did not bind')
    create_line(form, 1, '1', '120', 'Baris kedua tetap terikat')
    form.locator('[name="item.1.diskon_jenis"]').select_option('nominal')
    form.locator('[name="item.1.diskon"]').fill('20')
    key = form.locator('[name=permintaan]').input_value()
    ident = form_identity(form)
    need(submit(form) == 422, 'Zero quantity Save was not rejected')
    form = editor()
    page.locator('#quote-error').wait_for(state='visible')
    need(form.locator('[name=permintaan]').input_value() == key and form.locator('[name=referensi]').input_value() == reference, 'Validation lost request/reference')
    need(form.locator('[name="item.0.jumlah"]').input_value() == '0' and form.locator('[name="item.0.jumlah"]').get_attribute('aria-invalid') == 'true', 'Invalid quantity not identified accessibly')
    need(form.locator('[name="item.1.deskripsi"]').input_value() == 'Baris kedua tetap terikat', 'Validation shifted paired rows')
    invalid, number = read_document(who, ident)
    need(invalid == [] and number is None and read_document(who, None) == count_before, 'Invalid Save allocated a version or number')
    form.locator('[name="item.0.jumlah"]').fill('2.5')
    stable_preview('Rp 350,00')
    form.locator('[name=pelanggan]').focus(); page.keyboard.press('Tab')
    need(form.evaluate('(f)=>f.contains(document.activeElement)'), 'Keyboard focus escaped editor')
    stable_preview('Rp 350,00'); page.locator('#quote-error').wait_for(state='hidden')
    overview(); stable_preview('Rp 350,00'); metrics('order-two-row-form-after-validation')
    page.screenshot(path=str(pictures / ('order-' + str(width) + '-' + theme + '-form-overview.png')), full_page=False)
    page.screenshot(path=str(pictures / ('order-' + str(width) + '-' + theme + '-form.png')), full_page=True)
    need(submit(form) == 303, 'Single order Save did not redirect')
    page.wait_for_url(ORIGIN + BASE + '/' + str(ident)); ready()
    versions, number = read_document(who, ident)
    need(len(versions) == 1 and versions[0][1] == 'open' and versions[0][2]['total_minor'] == 35000, 'Order create SQL state/total differs')
    need(number and re.fullmatch('PS-2026-[0-9]{6,}', number[0]), 'Automatic order number missing')
    need(page.locator('.quote-lines').first.locator('tbody tr').count() == 2, 'Order detail lost commercial items')
    fulfilment = page.get_by_role('region', name='Pemenuhan pesanan', exact=True)
    if width<761:
        cards=page.locator('.order-fulfilment-card')
        need(cards.count()==2 and all(cards.nth(i).is_visible()and all(label in cards.nth(i).inner_text()for label in('Dipesan','Sudah dikirim','Sisa'))for i in range(2)), 'Mobile fulfilment cards/labels absent')
    else:
        need(fulfilment.is_visible()and fulfilment.locator('tbody tr').count() == 2 and all(label in fulfilment.inner_text() for label in ('Dipesan', 'Sudah dikirim', 'Sisa')), 'Fulfilment table labels/rows absent')
    need(page.locator('form[data-quote-mark]').count() == 0, 'Order offers arbitrary manual fulfilment status')
    need(page.get_by_role('link', name='Buat Pengiriman', exact=True).count() == 0, 'Unimplemented delivery action is advertised')

    page.get_by_role('link', name='Ubah Pemesanan', exact=True).click(); form = editor()
    form.locator('[name=referensi]').fill(reference + '-ubah')
    form.locator('[name="item.0.jumlah"]').fill('3.5')
    form.locator('[name="item.1.deskripsi"]').fill('Baris kedua diperbarui')
    stable_preview('Rp 450,00')
    need(submit(form) == 303, 'Order edit did not redirect')
    page.wait_for_url(ORIGIN + BASE + '/' + str(ident)); ready()
    versions, _ = read_document(who, ident)
    need(len(versions) == 2 and versions[0][2]['total_minor'] == 35000 and versions[1][2]['total_minor'] == 45000, 'Edit overwrote source or total differs')
    need(versions[1][2]['isian']['item'][1]['deskripsi'] == 'Baris kedua diperbarui', 'Edited item pairing differs in SQL')
    overview(); metrics('order-edited-detail')
    page.screenshot(path=str(pictures / ('order-' + str(width) + '-' + theme + '-detail.png')), full_page=True)
    page.locator('details.quote-evidence > summary').click()
    page.get_by_role('link', name='Versi 1', exact=True).click(); ready()
    need('baca saja' in page.locator('#main-content').inner_text(), 'Historical order not marked read-only')
    need(page.get_by_role('link', name='Ubah Pemesanan', exact=True).count() == 0 and page.locator('form[data-quote-delete],form[data-quote-mark]').count() == 0, 'Historical order exposes mutations')
    need('Rp 350,00' in page.locator('.quote-impact').inner_text(), 'Historical amount changed')
    page.get_by_role('link', name='Buka versi terbaru', exact=True).click(); ready()
    page.get_by_role('link', name='Hapus Pemesanan', exact=True).click(); ready()
    page.locator('form[data-quote-delete]').get_by_role('link', name='Batal', exact=True).click(); ready()
    need(len(read_document(who, ident)[0]) == 2, 'Delete confirmation/Cancel mutated order')
    page.get_by_role('link', name='Hapus Pemesanan', exact=True).click(); ready()
    page.locator('form[data-quote-delete]').get_by_role('button', name='Hapus Pemesanan', exact=True).click()
    page.wait_for_url(ORIGIN + BASE + '/' + str(ident)); ready()
    versions, current_number = read_document(who, ident)
    need(len(versions) == 3 and versions[-1][1] == 'dihapus' and current_number == number, 'Delete did not preserve numbered audit chain')
    need(page.get_by_role('link', name='Ubah Pemesanan', exact=True).count() == 0, 'Deleted order exposes Edit')
    report['checks'].append(dict(case='order-real-login-company-invalid-create-edit-history-cancel-delete', width=width, theme=theme,
                                 versions=3, created_total_minor=35000, edited_total_minor=45000, auth_cookie_attributes=True, retained_input=True))

    # Create and accept a quote through ordinary UI, then follow its contextual
    # action. Opening or cancelling a source-based form must not consume it.
    page.goto(ORIGIN + QUOTE); ready()
    quote_count_before = read_document(who, None, module='penawaran')
    page.get_by_role('link', name='Tambah Penawaran', exact=True).click(); form = editor()
    form.locator('[name=pelanggan]').select_option(str(customers[who]))
    form.locator('[name=tanggal]').fill('06-12-2026')
    quote_reference = 'PN-TO-PS-' + str(width) + '-' + theme
    form.locator('[name=referensi]').fill(quote_reference)
    create_line(form, 0, '4', '125', 'Sumber pemesanan tetap')
    quote_ident = form_identity(form)
    stable_preview('Rp 500,00')
    need(submit(form) == 303, 'Quote Save did not redirect')
    page.wait_for_url(ORIGIN + QUOTE + '/' + str(quote_ident)); ready()
    mark = page.locator('form[data-quote-mark]')
    mark.locator('[name=status]').select_option('diterima')
    action = mark.get_attribute('action')
    with page.expect_response(lambda response: response.url == ORIGIN + action and response.request.method == 'POST') as accepted:
        mark.get_by_role('button', name='Simpan Status', exact=True).click()
    need(accepted.value.status == 303, 'Accepted quote status did not redirect')
    page.wait_for_url(ORIGIN + QUOTE + '/' + str(quote_ident)); ready()
    quote_before = read_document(who, quote_ident, module='penawaran')
    need(len(quote_before[0]) == 2 and quote_before[0][-1][1] == 'diterima' and read_document(who, None, module='penawaran') == quote_count_before + 1, 'Quote UI did not create one accepted version chain')
    order_count = read_document(who, None)
    page.get_by_role('link', name='Buat Pemesanan', exact=True).click(); form = editor()
    source_id = form.locator('[name=asal_penawaran]').input_value()
    UUID(source_id)
    need(form.locator('[name=referensi]').input_value() == quote_reference and form.locator('[name="item.0.jumlah"]').input_value() == '4', 'Source form did not prefill quote commercial fields')
    need('Satu versi penawaran diterima' in page.locator('#main-content').inner_text(), 'Source-version reuse rule not visible')
    form.locator('[data-quote-cancel]').click(); ready()
    need(read_document(who, None) == order_count and read_document(who, quote_ident, module='penawaran') == quote_before, 'Source form GET/Cancel changed source or order')
    page.goto(ORIGIN + QUOTE + '/' + str(quote_ident)); ready()
    page.get_by_role('link', name='Buat Pemesanan', exact=True).click(); form = editor()
    linked_ident = form_identity(form)
    need(form.locator('[name=asal_penawaran]').input_value() == source_id, 'Reopened source form changed version identity')
    stable_preview('Rp 500,00'); metrics('order-from-accepted-quote-form')
    page.screenshot(path=str(pictures / ('order-' + str(width) + '-' + theme + '-source-form.png')), full_page=True)
    need(submit(form) == 303, 'Source-based order Save did not redirect')
    page.wait_for_url(ORIGIN + BASE + '/' + str(linked_ident)); ready()
    linked, linked_number = read_document(who, linked_ident)
    source = linked[0][2]['asal_penawaran']
    need(len(linked) == 1 and linked[0][1] == 'open' and source['id'] == source_id and source['akar'] == str(quote_ident) and source['revisi'] == 2, 'Order did not persist pinned source identity')
    need(source['snapshot'] == quote_before[0][-1][2] and linked[0][2]['isian'] == quote_before[0][-1][2]['isian'], 'Source snapshot or copied fields changed')
    need(linked_number and linked_number != quote_before[1] and re.fullmatch('PS-2026-[0-9]{6,}', linked_number[0]), 'Order inherited quote number instead of own automatic number')
    need(read_document(who, quote_ident, module='penawaran') == quote_before, 'Saving order mutated accepted quote')
    need(read_document(who, None) == order_count + 1, 'Source-based Save allocated more than one order')
    overview(); metrics('order-from-accepted-quote-detail')
    page.screenshot(path=str(pictures / ('order-' + str(width) + '-' + theme + '-source-detail.png')), full_page=True)
    # A second visit points to the existing order, without saving another one.
    page.goto(ORIGIN + QUOTE + '/' + str(quote_ident)); ready()
    page.get_by_role('link', name='Buat Pemesanan', exact=True).click(); ready()
    need('sudah memiliki pemesanan' in page.locator('#main-content').inner_text(), 'Reused source version has no clear existing-order outcome')
    need(page.locator('form[data-quote-editor]').count() == 0 and read_document(who, None) == order_count + 1, 'Reused source version opened a second writable order')
    need(read_document(who, quote_ident, module='penawaran') == quote_before, 'Existing-order readback mutated source')
    report['checks'].append(dict(case='quote-ui-accepted-source-form-cancel-single-order-pinned-source', width=width, theme=theme,
                                 quote_versions=2, order_versions=1, source_and_fields_immutable=True, source_get_cancel_without_write=True, own_auto_number=True))

    page.goto(ORIGIN + '/keluar')
    page.get_by_role('button', name='Keluar', exact=True).click(); page.wait_for_url(ORIGIN + '/login')
    need(not any(cookie['name'] in ('lajur_session', 'lajur_csrf') for cookie in context.cookies()), 'Logout did not clear authentication cookies')
