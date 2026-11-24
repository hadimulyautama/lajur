"""Oracle transaksi utang di PostgreSQL dan Chromium sekali pakai milik CI."""
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from unittest.mock import patch
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import psycopg
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app import biaya_terutang, db
from app.main import app
from kontak_pg import base, env, host, login, loopback_web, origin, passwords, real
from produk_pg import expect, submit

ROOT = '/biaya-terutang'
FLAG = 'LAJUR_BIAYA_TERUTANG_ENABLED'
RESTORED = 'biaya_terutang_ci_after'
PAY = 'SELECT lajur.bayar_biaya_terutang(%s,%s,%s,%s,%s)'
JOURNALS = ('draf', 'jurnal', 'baris_jurnal', 'audit_posting', 'audit_draf')
MODULE = ('biaya_terutang', 'pembayaran_biaya_terutang', 'pembalikan_biaya_terutang', 'audit_biaya_terutang')


def fid(name):
    return uuid5(NAMESPACE_URL, 'https://test.invalid/biaya-terutang/' + name)


@contextmanager
def settings(enabled=True):
    flags = dict(env, LAJUR_PRODUK_ENABLED='1', LAJUR_PAJAK_ENABLED='1')
    flags[FLAG] = '1' if enabled else '0'
    with patch.dict(os.environ, flags), patch.object(db.psycopg, 'connect', side_effect=lambda **kw: real(**dict(kw, hostaddr='127.0.0.1'))):
        yield


def tenants(admin):
    rows = admin.execute('SELECT perusahaan_id,pengguna_id FROM lajur.prinsipal ORDER BY role_name').fetchall()
    assert len(rows) == 2 and rows[0][0] != rows[1][0] and rows[0][1] != rows[1][1]
    return rows


def headers(client, company):
    return dict(csrf=client.cookies['lajur_csrf'], company=str(company))


def setup_suppliers():
    with settings(False), real(**base, autocommit=True) as admin:
        for (tenant, _), suffix in zip(tenants(admin), 'ab', strict=True):
            client = login(suffix)
            for kind in ('pemasok', 'pelanggan') if suffix == 'a' else ('pemasok',):
                contact = fid(kind + '-' + suffix)
                form = dict(headers(client, tenant), revisi='0', tipe=kind, nama='QA ' + kind + ' ' + suffix.upper())
                expect(submit(client, '/kontak/' + str(contact), form), 303)
                assert admin.execute('SELECT aktif,tipe FROM lajur.kontak WHERE perusahaan_id=%s AND id=%s',
                                     (tenant, contact)).fetchone() == (True, [kind])
            expect(submit(client, '/logout', {'csrf': client.cookies['lajur_csrf']}), 303)
    print('PASS synthetic suppliers and customer-only contact through existing staff route')


def missing_schema():
    client = TestClient(app, base_url=origin)
    with settings(False):
        expect(client.get('/health'), 200)
    with settings():
        expect(client.get('/health'), 503)
    print('PASS AP readiness requires additive migration only when enabled')


def limited(who, database='postgres'):
    role = 'lajur_pilot_' + who
    return real(**dict(base, user=role, password=passwords[role], dbname=database), autocommit=True)


def amounts(admin, ident):
    return admin.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',
                         (ident,)).fetchall()


def check_entry(admin, journal, company, actor, day, debit, credit, amount):
    assert admin.execute('SELECT perusahaan_id,diposting_oleh,tanggal FROM lajur.jurnal WHERE id=%s',
                         (journal,)).fetchone() == (company, actor, date.fromisoformat(day))
    assert sorted(amounts(admin, journal)) == sorted([(debit, amount, 0), (credit, 0, amount)])
    assert admin.execute('SELECT perusahaan_id,pengguna_id FROM lajur.audit_posting WHERE jurnal_id=%s',
                         (journal,)).fetchall() == [(company, actor)]


def counts(admin, tables):
    return tuple(admin.execute('SELECT count(*) FROM lajur.' + name).fetchone()[0] for name in tables)


def draft(client, tenant, suffix, name, day='2026-01-10', due='2026-01-31'):
    return dict(headers(client, tenant), id=str(fid(name)), revisi='0', request_key=str(uuid4()),
                pemasok_id=str(fid('pemasok-' + suffix)), akun_beban='5600', jumlah='1250000',
                tanggal=day, jatuh_tempo=due, keterangan=name)


def revision(admin, value):
    return admin.execute('SELECT revisi FROM lajur.biaya_terutang WHERE id=%s', (value,)).fetchone()[0]


def do_once(client, path, form):
    made = expect(submit(client, path, form), 303)
    return made.headers['location']


def replay(client, path, form, admin):
    first = do_once(client, path, form)
    after = counts(admin, JOURNALS + MODULE)
    assert do_once(client, path, form) == first
    assert counts(admin, JOURNALS + MODULE) == after
    return first


def journal_for(admin, key):
    record = admin.execute('SELECT hasil_id FROM lajur.audit_biaya_terutang WHERE permintaan_id=%s', (key,)).fetchall()
    assert len(record) == 1
    return record[0][0]


def check_report(connection, ident, day, balance, difference=0, bucket=None, days_late=None):
    report = biaya_terutang.laporan(connection, date.fromisoformat(day))
    match = [row for row in report['dokumen'] if row['id'] == ident]
    assert bool(match) == bool(balance), ('open documents', day)
    if balance:
        assert len(match) == 1 and match[0]['sisa'] == balance, ('outstanding', day)
        if days_late is not None:
            assert match[0]['umur_hari'] == days_late, ('days past due', day)
        if bucket:
            assert match[0]['kategori'] == bucket and report['umur'][bucket] == balance, ('aging', day)
    assert report['total_sisa'] == balance, ('supplier grand total', day)
    assert sum(row['sisa'] for row in report['pemasok']) == balance, ('supplier rollup', day)
    control = [row for row in report['kontrol'] if row['akun_utang'] == '2100']
    if control or balance or difference:
        assert len(control) == 1
        assert (control[0]['buku_besar'], control[0]['pembantu'], control[0]['selisih']) == (
            balance + difference, balance, difference), ('control reconciliation', day)


def chronological(connection):
    doc = fid('QA jasa Januari')
    for day, balance, bucket, days_late in (
        ('2026-01-09', 0, None, None), ('2026-01-10', 125000000, 'belum', None),
        ('2026-01-19', 125000000, 'belum', None), ('2026-01-20', 80000000, 'belum', None),
        ('2026-01-31', 80000000, 'jatuh_hari_ini', 0), ('2026-02-01', 80000000, '1_30', 1),
        ('2026-02-04', 80000000, '1_30', 4), ('2026-02-05', 0, None, None),
    ):
        check_report(connection, doc, day, balance, bucket=bucket, days_late=days_late)
    check_report(connection, doc, '2026-02-06', 0, difference=7500000)


def payment(common, day, amount, account='1110'):
    return dict(common, tanggal=day, jumlah=str(amount), akun_kas=account, request_key=str(uuid4()))


def closed_period(admin, tenant):
    return admin.execute("UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND '2026-01-10' BETWEEN awal AND akhir RETURNING id", (tenant,)).fetchone()[0]


def write_golden(admin, a, b, tenant, other, actor):
    form = draft(a, tenant, 'a', 'QA jasa Januari')
    doc = UUID(form['id'])
    url = ROOT + '/' + str(doc)
    common = headers(a, tenant)
    before = counts(admin, JOURNALS)
    base_counts = counts(admin, MODULE)
    for invalid in (dict(pemasok_id=str(fid('pelanggan-a'))), dict(pemasok_id=str(fid('pemasok-b'))),
                    dict(jumlah='0'), dict(akun_beban='2100'), dict(akun_beban='5000')):
        invalid_response = expect(submit(a, ROOT + '/baru', dict(form, **invalid)), 422)
        assert form['keterangan'] in invalid_response.text and form['request_key'] in invalid_response.text
    expect(submit(a, ROOT + '/baru', dict(form, csrf='keliru')), 403)
    expect(a.post(ROOT + '/baru', json={}, headers={'Origin':origin}), 415)
    expect(a.post(ROOT + '/baru', data=form, headers={'Origin':'https://example.invalid'}), 403)
    expect(a.post(ROOT + '/baru', content=b'x' * 8200, headers={
        'Content-Type':'application/x-www-form-urlencoded','Origin':origin}), 413)
    expect(submit(a, ROOT + '/baru', dict(form, company=str(other))), 409)
    assert counts(admin, MODULE) == base_counts
    assert replay(a, ROOT + '/baru', form, admin) == url
    assert counts(admin, JOURNALS) == before
    assert form['keterangan'] in expect(login('a').get(url), 200).text
    assert form['keterangan'] not in b.get(url).text
    assert admin.execute('SELECT jurnal_id FROM lajur.biaya_terutang WHERE id=%s', (doc,)).fetchone() == (None,)
    with limited('a') as read:
        check_report(read, doc, '2026-01-12', 0)
    # Existing draft cannot silently become a different request on replay.
    expect(submit(a, ROOT + '/baru', dict(form, jumlah='1250001')), 409)

    post = dict(common, request_key=str(uuid4()), revisi=str(revision(admin, doc)))
    period = closed_period(admin, tenant)
    try:
        expect(submit(a, url + '/posting', post), 409)
    finally:
        admin.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s', (period,))
    assert counts(admin, JOURNALS) == before
    replay(a, url + '/posting', post, admin)
    journal = journal_for(admin, post['request_key'])
    check_entry(admin, journal, tenant, actor, '2026-01-10', '5600', '2100', 125000000)
    assert admin.execute('SELECT jurnal_id FROM lajur.biaya_terutang WHERE id=%s', (doc,)).fetchone() == (journal,)
    # A supplier can be archived or remapped after recognition. Exercise settlement of
    # its old document through the restricted company role, then roll the entire case back.
    snapshot = counts(admin, JOURNALS + MODULE)
    with admin.transaction(force_rollback=True):
        changed = admin.execute(
            """UPDATE lajur.kontak SET aktif=false,detail=detail || '{"akun_utang":"2291"}'::jsonb
               WHERE perusahaan_id=%s AND id=%s AND aktif""", (tenant, form['pemasok_id']))
        assert changed.rowcount == 1
        admin.execute('SET LOCAL SESSION AUTHORIZATION lajur_pilot_a')
        archived_payment = admin.execute(PAY, (doc, uuid4(), date(2026,1,20), '1110', 100)).fetchone()[0]
        assert sorted(amounts(admin, archived_payment)) == sorted([('2100', 100, 0), ('1110', 0, 100)])
    assert counts(admin, JOURNALS + MODULE) == snapshot
    first = payment(common, '2026-01-20', 450000)
    for invalid in (dict(akun_kas='1200'), dict(jumlah='0'), dict(tanggal='2026-01-09')):
        expect(submit(a, url + '/bayar', dict(first, **invalid)), 422)
    before = counts(admin, JOURNALS + MODULE)
    period = closed_period(admin, tenant)
    try:
        expect(submit(a, url + '/bayar', first), 409)
    finally:
        admin.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s', (period,))
    assert counts(admin, JOURNALS + MODULE) == before

    # Fail at the event audit, after the production writer attempted its work.
    admin.execute("ALTER TABLE lajur.audit_biaya_terutang ADD CONSTRAINT qa_utang_audit CHECK (tindakan<>'bayar') NOT VALID")
    try:
        with TestClient(app, base_url=origin, raise_server_exceptions=False, cookies=a.cookies) as attempt:
            failure = submit(attempt, url + '/bayar', first)
            assert 400 <= failure.status_code < 600
    finally:
        admin.execute('ALTER TABLE lajur.audit_biaya_terutang DROP CONSTRAINT qa_utang_audit')
    assert counts(admin, JOURNALS + MODULE) == before
    assert revision(admin, doc) == 2
    replay(a, url + '/bayar', first, admin)
    check_entry(admin, journal_for(admin, first['request_key']), tenant, actor, first['tanggal'], '2100', '1110', 45000000)
    expect(submit(a, url + '/bayar', dict(first, jumlah='450001')), 409)
    correction = dict(common, tanggal='2026-01-21', request_key=str(uuid4()), alasan='Dibatalkan setelah dibayar')
    before = counts(admin, JOURNALS + MODULE)
    expect(submit(a, url + '/koreksi', correction), 409)
    assert counts(admin, JOURNALS + MODULE) == before
    final = payment(common, '2026-02-05', 800000, account='1130')
    replay(a, url + '/bayar', final, admin)
    check_entry(admin, journal_for(admin, final['request_key']), tenant, actor, final['tanggal'], '2100', '1130', 80000000)
    assert admin.execute('SELECT tindakan,pengguna_id FROM lajur.audit_biaya_terutang WHERE biaya_id=%s ORDER BY revisi', (doc,)).fetchall() == [
        ('buat', actor), ('posting', actor), ('bayar', actor), ('bayar', actor)]
    assert admin.execute('SELECT sum(jumlah),count(*) FROM lajur.pembayaran_biaya_terutang WHERE biaya_id=%s', (doc,)).fetchone() == (125000000, 2)
    assert len({journal, journal_for(admin, first['request_key']), journal_for(admin, final['request_key'])}) == 3
    return doc


def manual_control_post(client, tenant):
    common = headers(client, tenant)
    url = do_once(client, '/draf', dict(common, debit_account='5600', credit_account='2100',
                  amount='75000', description='QA jurnal manual kewajiban tanpa pemasok'))
    html = expect(client.get(url), 200).text
    key = re.search(r'name="request_key" value="([0-9a-f-]+)"', html).group(1)
    version = re.search(r'name="revision" value="(\d+)"', html).group(1)
    do_once(client, url + '/posting', dict(common, request_key=key, revision=version, posting_date='2026-02-06'))


def receipts_by_date(admin, doc):
    return admin.execute('SELECT tanggal,jumlah FROM lajur.pembayaran_biaya_terutang WHERE biaya_id=%s ORDER BY tanggal',
                         (doc,)).fetchall()


def race(admin, client, tenant):
    form = draft(client, tenant, 'b', 'QA tagihan dua pembayaran bersamaan', '2026-03-01', '2026-03-20')
    doc = UUID(form['id'])
    url = do_once(client, ROOT + '/baru', form)
    common = headers(client, tenant)
    do_once(client, url + '/posting', dict(common, request_key=str(uuid4()), revisi='1'))
    do_once(client, url + '/bayar', payment(common, '2026-03-10', 450000))
    keys = [uuid4(), uuid4()]
    before = counts(admin, JOURNALS + MODULE)
    day = date(2026, 3, 11)
    def arguments(key):
        return (doc, key, day, '1110', 50000000)

    with limited('b') as leader, limited('b') as contender:
        contender.execute("SET statement_timeout='10s'")
        def pay_concurrent():
            try:
                contender.execute(PAY, arguments(keys[1]))
            except psycopg.Error as exc:
                return exc.sqlstate
            return 'committed'
        with ThreadPoolExecutor(max_workers=1) as pool:
            with leader.transaction():
                receipt = leader.execute(PAY, arguments(keys[0])).fetchone()[0]
                future = pool.submit(pay_concurrent)
                deadline = time.monotonic() + 4
                while leader.info.backend_pid not in admin.execute(
                        'SELECT pg_blocking_pids(%s)', (contender.info.backend_pid,)).fetchone()[0]:
                    if time.monotonic() > deadline:
                        raise AssertionError('contender did not wait for concurrent payment')
                    time.sleep(.02)
            rejection = future.result(timeout=11)
            assert rejection == 'P0003', ('overpayment SQLSTATE', rejection)
        assert leader.execute(PAY, arguments(keys[0])).fetchone() == (receipt,)
        report = biaya_terutang.laporan(contender, day)
        assert report['total_sisa'] == 30000000
    delta = tuple(v-b for v, b in zip(counts(admin, JOURNALS + MODULE), before, strict=True))
    # One canonical draft + journal, two lines, one posting audit, one draft audit, one payment and one module audit.
    assert delta == (1, 1, 2, 1, 1, 0, 1, 0, 1)
    assert receipts_by_date(admin, doc) == [(date(2026, 3, 10), 45000000), (day, 50000000)]
    assert not admin.execute('SELECT hasil_id FROM lajur.audit_biaya_terutang WHERE permintaan_id=%s', (keys[1],)).fetchall()
    assert admin.execute('SELECT tindakan FROM lajur.audit_biaya_terutang WHERE biaya_id=%s ORDER BY revisi', (doc,)).fetchall() == [
        ('buat',), ('posting',), ('bayar',), ('bayar',)]
    print('PASS independently contending PostgreSQL authorized sessions, one accepted payment and correct balance')


def reversal(admin, a, tenant, actor):
    form = draft(a, tenant, 'a', 'QA koreksi tanpa pembayaran', '2026-04-01', '2026-04-15')
    doc = UUID(form['id'])
    common = headers(a, tenant)
    url = do_once(a, ROOT + '/baru', form)
    do_once(a, url + '/posting', dict(common, request_key=str(uuid4()), revisi='1'))
    request = dict(common, tanggal='2026-04-04', alasan='Duplikat tagihan sintetis', request_key=str(uuid4()))
    baseline = counts(admin, JOURNALS + MODULE)
    period = closed_period(admin, tenant)
    try:
        expect(submit(a, url + '/koreksi', request), 409)
    finally:
        admin.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s', (period,))
    assert counts(admin, JOURNALS + MODULE) == baseline
    replay(a, url + '/koreksi', request, admin)
    entry = journal_for(admin, request['request_key'])
    assert admin.execute('SELECT jurnal_id,alasan,dibalik_oleh FROM lajur.pembalikan_biaya_terutang WHERE biaya_id=%s', (doc,)).fetchone() == (
        entry, request['alasan'], actor)
    check_entry(admin, entry, tenant, actor, '2026-04-04', '2100', '5600', 125000000)
    assert receipts_by_date(admin, doc) == []
    expect(submit(a, url + '/bayar', payment(common, '2026-04-05', 1000)), 409)
    expect(submit(a, url + '/koreksi', dict(request, alasan='Alasan berbeda')), 409)
    with limited('a') as reader:
        check_report(reader, doc, '2026-04-03', 125000000, difference=7500000)
        check_report(reader, doc, '2026-04-04', 0, difference=7500000)


def isolation(admin, a, b, tenant, other, actor, actor_b, doc):
    common = headers(a, tenant)
    url = ROOT + '/' + str(doc)
    payload = payment(common, '2026-05-04', 10)
    before = counts(admin, JOURNALS + MODULE)
    text = 'QA jasa Januari'
    assert text not in b.get(ROOT).text and text not in b.get(url).text
    expect(submit(b, url + '/bayar', dict(payload, **headers(b, other))), 404)
    with limited('b') as reader:
        assert not reader.execute('SELECT id FROM lajur.biaya_terutang WHERE id=%s', (doc,)).fetchall()
    admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s AND pengguna_id=%s", (tenant, actor))
    try:
        expect(a.get(ROOT), 403)
        expect(submit(a, url + '/bayar', payload), 403)
        with limited('a') as denied:
            try:
                denied.execute(PAY, (doc, uuid4(), date(2026, 5, 4), '1110', 1000))
            except psycopg.Error as exc:
                assert exc.sqlstate in ('P0002', '42501')
            else:
                raise AssertionError('role bound to viewer could pay')
    finally:
        admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s AND pengguna_id=%s", (tenant, actor))
    with admin.transaction():
        admin.execute("INSERT INTO lajur.keanggotaan VALUES (%s,%s,'admin',true)", (actor, other))
        admin.execute("UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name='lajur_pilot_b'", (actor,))
    try:
        staff = login('a')
        token = staff.cookies['lajur_csrf']
        expect(submit(staff, '/perusahaan', dict(csrf=token,company=str(tenant))), 303)
        assert text in expect(staff.get(url), 200).text
        expect(submit(staff, '/perusahaan', dict(csrf=token,company=str(other))), 303)
        stale = dict(payload, csrf=token)
        expect(submit(staff, url + '/bayar', stale), 409)
        expect(submit(staff, ROOT + '/baru', draft(staff, tenant, 'a', 'QA tab usang')), 409)
        assert text not in expect(staff.get(ROOT), 200).text
        expect(submit(staff, '/logout', {'csrf':token}), 303)
    finally:
        with admin.transaction():
            admin.execute("UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name='lajur_pilot_b'", (actor_b,))
            admin.execute('DELETE FROM lajur.keanggotaan WHERE pengguna_id=%s AND perusahaan_id=%s', (actor, other))
    assert counts(admin, JOURNALS + MODULE) == before


def enter_browser(page, who):
    page.goto(origin + '/login')
    page.get_by_label('Email', exact=True).fill('admin-' + who + '@contoh.invalid')
    page.get_by_label('Kata sandi', exact=True).fill('synthetic-only-login-' + who + ('-444' if who == 'a' else '-555'))
    page.locator('button[type=submit]').press('Enter')
    page.wait_for_url(origin + '/draf')


def in_view(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def press_submit(page, form, suffix):
    with page.expect_response(lambda res: res.request.method == 'POST' and res.url.endswith(suffix)) as receipt:
        form.get_by_role('button', name={'/baru':'Simpan draf', '/posting':'Posting biaya', '/bayar':'Catat pembayaran'}[suffix], exact=True).press('Enter')
    assert receipt.value.status == 303, ('browser', suffix, receipt.value.status)
    target = receipt.value.header_value('location')
    assert re.fullmatch(r'/biaya-terutang/[0-9a-f-]{36}', target), 'unexpected browser redirect'
    page.wait_for_url(origin + target, wait_until='load')
    return target


def browser_checks():
    with loopback_web() as (port, pin), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ['CHROME_BIN'], args=[
            '--no-sandbox', '--no-proxy-server',
            f'--host-resolver-rules=MAP {host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
            '--ignore-certificate-errors-spki-list=' + pin])
        for who, width, height in (('a', 390, 844), ('b', 1366, 900)):
            viewport = {'width':width,'height':height}
            label = 'QA browser baru ' + who
            with browser.new_context(viewport=viewport, service_workers='block') as ctx:
                page = ctx.new_page()
                enter_browser(page, who)
                page.get_by_role('navigation', name='Navigasi utama').get_by_role('link', name='Biaya', exact=True).press('Enter')
                page.get_by_role('link', name='Tambah biaya', exact=True).press('Enter')
                page.get_by_role('link', name='Bayar sekarang', exact=True).wait_for()
                page.locator('select[name=sumber]:visible:enabled').wait_for()
                in_view(page)
                link = page.locator('a:visible[href="/biaya-terutang/baru"]').first
                link.wait_for()
                in_view(page)
                link.press('Enter')
                supplier = page.locator('select[name=pemasok_id]:visible:enabled')
                supplier.wait_for()
                supplier.focus()
                supplier.press('Tab')
                assert not supplier.evaluate('(el)=>el===document.activeElement')
                form = page.locator('form[method=post]').filter(has=supplier)
                supplier.select_option(str(fid('pemasok-' + who)))
                form.locator('[name=tanggal]').fill('2026-05-01')
                form.locator('[name=jatuh_tempo]').fill('2026-05-15')
                form.locator('[name=akun_beban]').select_option('5600')
                form.locator('[name=jumlah]').fill('12000')
                form.locator('[name=keterangan]').fill(label)
                in_view(page)
                path = press_submit(page, form, '/baru')
                post = page.locator('form[action$="/posting"]:visible').filter(has=page.locator('button:enabled'))
                post.wait_for()
                press_submit(page, post, '/posting')
                pay = page.locator('form[action$="/bayar"]:visible').filter(has=page.locator('button:enabled'))
                pay.wait_for()
                pay.locator('[name=tanggal]').fill('2026-05-02')
                pay.locator('[name=akun_kas]').select_option('1110')
                pay.locator('[name=jumlah]').fill('2000')
                press_submit(page, pay, '/bayar')
            # Fetch with a separate browser session, not a cached form in the prior context.
            with browser.new_context(viewport=viewport, service_workers='block') as fresh:
                page = fresh.new_page()
                enter_browser(page, who)
                page.goto(origin + path)
                page.get_by_text(label, exact=False).first.wait_for()
                in_view(page)
                page.goto(origin + ROOT + '/laporan?per=2026-05-02')
                page.get_by_text('QA pemasok ' + who.upper(), exact=False).first.wait_for()
                in_view(page)
        browser.close()
    print('PASS staff Chromium at 390/1366: keyboard draft, posted accrual, payment, fresh session and supplier report')


def restored(database):
    with real(**dict(base, dbname=database), autocommit=True) as admin:
        assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone() == (database, '180007')
        (ca, actor), (cb, _) = tenants(admin)
        doc = fid('QA jasa Januari')
        journals = admin.execute('SELECT tindakan,hasil_id FROM lajur.audit_biaya_terutang WHERE biaya_id=%s ORDER BY revisi', (doc,)).fetchall()
        assert [v[0] for v in journals] == ['buat','posting','bayar','bayar']
        for (_, journal), (day, debit, credit, amount) in zip(journals[1:], [
                ('2026-01-10','5600','2100',125000000), ('2026-01-20','2100','1110',45000000),
                ('2026-02-05','2100','1130',80000000)], strict=True):
            check_entry(admin, journal, ca, actor, day, debit, credit, amount)
        with limited('a', database) as a, limited('b', database) as b:
            chronological(a)
            check_report(b, doc, '2026-02-06', 0)
            for conn, current, foreign in ((a, ca, cb),(b, cb, ca)):
                assert conn.execute('SELECT count(*) FROM lajur.biaya_terutang WHERE perusahaan_id=%s', (current,)).fetchone()[0] > 0
                assert conn.execute('SELECT count(*) FROM lajur.biaya_terutang WHERE perusahaan_id=%s', (foreign,)).fetchone() == (0,)
        print('PASS source-to-restored journal chains, historical supplier balances, control discrepancy and real RLS roles')


def run():
    with settings(), real(**base, autocommit=True) as admin:
        assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone() == ('postgres','180007')
        (ca,actor), (cb,actor_b) = tenants(admin)
        expect(TestClient(app, base_url=origin).get('/health'), 200)
        a,b = login('a'),login('b')
        with patch.dict(os.environ, {FLAG:'0'}):
            expect(a.get(ROOT),404)
            assert 'href="/biaya/baru"' in a.get('/biaya').text
            assert 'Bayar nanti</a>' not in a.get('/biaya/baru').text
        golden = write_golden(admin, a, b, ca, cb, actor)
        manual_control_post(a, ca)
        with limited('a') as read:
            chronological(read)
        print('PASS January/February supplier balance, separate manual GL difference, canonical lines, replay and failed audit rollback')
        reversal(admin, a, ca, actor)
        isolation(admin, a, b, ca, cb, actor, actor_b, golden)
        race(admin, b, cb)
        browser_checks()


if __name__ == '__main__':
    if sys.argv[1:] == ['--suppliers']:
        setup_suppliers()
    elif sys.argv[1:] == ['--before']:
        missing_schema()
    elif sys.argv[1:] == ['--restored']:
        restored(RESTORED)
    elif not sys.argv[1:]:
        run()
    else:
        raise SystemExit(2)
