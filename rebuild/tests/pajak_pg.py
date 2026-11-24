"""PPN catalog acceptance. Inherits the guarded, loopback-only PostgreSQL 18.7 CI fixture."""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app import db
from app.main import app
from kontak_pg import base, env, host, login, loopback_web, origin, passwords, real
from produk_pg import expect, submit


REFERENCE = 'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021'
LEGACY = ('rekening', 'audit_rekening', 'draf', 'jurnal', 'baris_jurnal', 'audit_posting',
          'periode', 'kontak', 'grup_kontak', 'audit_kontak', 'audit_grup_kontak',
          'produk', 'satuan', 'konversi_satuan', 'audit_produk')
WRITE = 'SELECT lajur.tambah_versi_pajak(' + ','.join(['%s'] * 17) + ')'


@contextmanager
def fixture_settings():
    with patch.dict(os.environ, dict(env, LAJUR_PRODUK_ENABLED='1', LAJUR_PAJAK_ENABLED='1')), patch.object(
        db.psycopg, 'connect', side_effect=lambda **kw: real(**dict(kw, hostaddr='127.0.0.1'))
    ):
        yield


def setup_accounts():
    # These account master changes precede the baseline dump, using only existing staff routes.
    with fixture_settings(), patch.dict(os.environ, {'LAJUR_PAJAK_ENABLED': '0'}), real(**base, autocommit=True) as admin:
        companies = dict(admin.execute('SELECT role_name,perusahaan_id FROM lajur.prinsipal').fetchall())
        for who in ('a', 'b'):
            client = login(who)
            headers = dict(csrf=client.cookies['lajur_csrf'], company=str(companies['lajur_pilot_' + who]))
            accounts = [('1291', 'PPN Masukan contoh', 'aset', 'debit', '1000'),
                        ('2291', 'PPN Keluaran contoh', 'liabilitas', 'kredit', '2000')]
            if who == 'a':
                accounts.extend([('2292', 'PPN Keluaran khusus A', 'liabilitas', 'kredit', '2000'),
                                 ('2293', 'PPN Keluaran arsip A', 'liabilitas', 'kredit', '2000')])
            for code, name, kind, normal, parent in accounts:
                account = dict(headers, kode=code, nama=name, kategori=kind, normal=normal, induk=parent)
                expect(submit(client, '/akun/baru', account), 303)
                if code == '2293':
                    expect(submit(client, '/akun/2293/ubah', dict(account, aktif='0')), 303)
            expect(submit(client, '/logout', {'csrf': headers['csrf']}), 303)
    print('PASS fixture staff created synthetic tax accounts before baseline dump')


def missing_schema():
    client = TestClient(app, base_url=origin)
    with fixture_settings():
        with patch.dict(os.environ, {'LAJUR_PAJAK_ENABLED': '0'}):
            expect(client.get('/health'), 200)
        expect(client.get('/health'), 503)
    print('PASS previous release healthy; enabling PPN before migration fails closed')


def fingerprint(admin, tables):
    # Compare complete fixture row sets, including dates, values and audit. Never log records.
    return tuple(admin.execute(
        "SELECT count(*),md5(COALESCE(string_agg(row_to_json(t)::text,'|' ORDER BY row_to_json(t)::text),'')) "
        'FROM lajur.' + table + ' t'
    ).fetchone() for table in tables)


def form(csrf, company, **fields):
    values = dict(csrf=csrf, company=str(company), revisi='0', versi_id=str(uuid4()),
                  kode='UJI-PPN', nama='Contoh pajak A', arah='jual', mulai='2018-01-01',
                  sampai='2018-12-31', perlakuan='terutang', tarif='1', metode='nilai_lain',
                  pembilang='11', penyebut='12', akun='2291', referensi=REFERENCE, pasal='Pasal contoh')
    values.update(fields)
    return values


def stored_version(admin, version):
    return admin.execute(
        'SELECT perusahaan_id, pajak_id, mulai, sampai, perlakuan, tarif, metode, pembilang, '
        'penyebut, akun, referensi, pasal FROM lajur.versi_pajak WHERE id=%s', (version,)
    ).fetchone()


def browser_checks():
    # Both companies start empty. First save through real staff UI in A must leave B empty.
    with loopback_web() as (port, pin), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ['CHROME_BIN'], args=[
            '--no-sandbox', '--no-proxy-server',
            f'--host-resolver-rules=MAP {host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
            '--ignore-certificate-errors-spki-list=' + pin])
        for who, width, height in (('a', 390, 844), ('b', 1366, 900)):
            with browser.new_context(viewport={'width': width, 'height': height}, service_workers='block') as ctx:
                page = ctx.new_page()
                page.goto(origin + '/login')
                page.get_by_label('Email', exact=True).fill(f'admin-{who}@contoh.invalid')
                page.get_by_label('Kata sandi', exact=True).fill(
                    'synthetic-only-login-' + who + ('-444' if who == 'a' else '-555'))
                page.locator('button[type=submit]').press('Enter')
                page.wait_for_url(origin + '/draf')
                page.locator('a[href="/pajak"]:visible').first.press('Enter')
                page.get_by_text('Belum ada aturan PPN aktif.', exact=True).wait_for()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.get_by_role('link', name='Tambah aturan PPN').press('Enter')
                code = page.locator('input[name=kode]:visible:enabled')
                code.wait_for()
                code.focus()
                code.press('Tab')
                assert not code.evaluate('(node)=>node===document.activeElement')
                editor = page.locator('form[method=post]').filter(has=code)
                code.fill('UJI-LAYAR')
                name = f'Contoh PPN layar {width}'
                for field, value in (('nama', name), ('mulai', '2041-01-01'), ('sampai', '2041-12-31')):
                    editor.locator(f'[name={field}]').fill(value)
                for field, value in (('arah', 'jual'), ('perlakuan', 'terutang'), ('metode', 'umum')):
                    editor.locator(f'[name={field}]').select_option(value)
                for field, value in (('tarif', '1'), ('pembilang', '1'), ('penyebut', '1'),
                                     ('referensi', REFERENCE), ('pasal', 'Pasal contoh')):
                    editor.locator(f'[name={field}]').fill(value)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                with page.expect_response(lambda r: r.request.method == 'POST' and '/pajak/' in r.url) as saved:
                    editor.get_by_role('button', name='Simpan versi', exact=True).press('Enter')
                assert saved.value.status == 303, ('browser save', width, saved.value.status)
                detail = saved.value.header_value('location')
                assert detail.startswith('/pajak/') and UUID(detail.removeprefix('/pajak/'))
                page.wait_for_url(origin + detail)
                page.goto(origin + '/pajak')
                link = page.locator('a:visible[href="' + detail + '"]')
                link.first.wait_for()
                assert name in page.locator('tr:visible').filter(has=link.first).inner_text()
                link.first.press('Enter')
                page.wait_for_url(origin + detail)
                reference = page.locator('details:visible').filter(has=page.locator('summary', has_text='Akun dan rujukan')).first
                reference.locator('summary').press('Enter')
                assert 'Pasal contoh' in reference.inner_text()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        browser.close()
    print('PASS Chromium phone and desktop: empty tenant catalog, keyboard creation and history')


def sql_args(rule, model):
    return (rule, int(model['revisi']), model['kode'], model['nama'], model['arah'], UUID(model['versi_id']),
            date.fromisoformat(model['mulai']), date.fromisoformat(model['sampai']) if model['sampai'] else None,
            model['perlakuan'], Decimal(model['tarif']) if model['tarif'] else None, model['metode'],
            int(model['pembilang']) if model['pembilang'] else None,
            int(model['penyebut']) if model['penyebut'] else None, model['akun'] or None,
            model['referensi'], model['pasal'], model.get('gantikan_terbuka') == '1')


def treatments(client, admin, tenant):
    csrf = client.cookies['lajur_csrf']
    cases = [
        ('nol', 'umum', '0', '1', '1'),
        ('dibebaskan', 'tidak_berlaku', '', '', ''),
        ('tidak_dipungut', 'tidak_berlaku', '', '', ''),
        ('bukan_objek', 'tidak_berlaku', '', '', ''),
        ('belum_ditetapkan', 'belum_ditetapkan', '', '', ''),
        ('terutang', 'khusus', '1', '', ''),
    ]
    for index, (treatment, method, rate, top, bottom) in enumerate(cases):
        value = form(csrf, tenant, kode=f'UJI-{index}', perlakuan=treatment, metode=method,
                     tarif=rate, pembilang=top, penyebut=bottom, akun='')
        if treatment == 'belum_ditetapkan':
            value.update(referensi='', pasal='')
        expect(submit(client, '/pajak/' + str(uuid4()) + '/versi', value), 303)
        row = stored_version(admin, value['versi_id'])
        assert row[4:] == (treatment, Decimal(rate) if rate else None, method,
                           int(top) if top else None, int(bottom) if bottom else None, None,
                           value['referensi'] or None, value['pasal'] or None)


def reactivation_checks(client, admin, tenant, rule, model):
    # Only the current/future version must be considered when reactivating. Test that mapped
    # account explicitly; changing a legacy account temporarily here must leave no final drift.
    archive = dict(csrf=model['csrf'], company=str(tenant), revisi='1', aktif='0')
    reenable = dict(archive, revisi='2', aktif='1')
    status = f'/pajak/{rule}/status'
    expect(submit(client, status, archive), 303)
    snapshot = fingerprint(admin, ('pajak', 'versi_pajak', 'audit_pajak'))
    account = model['akun']
    assert admin.execute('UPDATE lajur.rekening SET aktif=false WHERE perusahaan_id=%s AND kode=%s AND aktif',
                         (tenant, account)).rowcount == 1
    try:
        expect(submit(client, status, reenable), 422)
        assert fingerprint(admin, ('pajak', 'versi_pajak', 'audit_pajak')) == snapshot
    finally:
        admin.execute('UPDATE lajur.rekening SET aktif=true WHERE perusahaan_id=%s AND kode=%s', (tenant, account))
    expect(submit(client, status, reenable), 303)


def concurrent_overlaps(admin, tenant):
    role = 'lajur_pilot_a'
    conninfo = dict(base, user=role, password=passwords[role])
    rule = uuid4()
    first = form('', tenant, kode='UJI-RACE')
    with real(**conninfo, autocommit=True) as leader, real(**conninfo, autocommit=True) as contender:
        leader.execute(WRITE, sql_args(rule, first))
        accepted = dict(first, revisi='1', versi_id=str(uuid4()), mulai='2019-01-01', sampai='2019-02-28')
        overlapping = dict(accepted, versi_id=str(uuid4()), mulai='2019-02-28', sampai='2019-03-31')

        def second_save():
            try:
                contender.execute(WRITE, sql_args(rule, overlapping))
            except psycopg.Error as exc:
                return exc.sqlstate
            return 'accepted'

        with ThreadPoolExecutor(max_workers=1) as thread:
            with leader.transaction():
                leader.execute(WRITE, sql_args(rule, accepted))
                contender.execute("SET statement_timeout='10s'")
                contender_pid = contender.info.backend_pid
                future = thread.submit(second_save)
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    blockers = admin.execute('SELECT pg_blocking_pids(%s)', (contender_pid,)).fetchone()[0]
                    if leader.info.backend_pid in blockers:
                        break
                    time.sleep(.02)
                else:
                    raise AssertionError('second database transaction failed to wait for the first writer')
            rejected = future.result(timeout=10)
            assert rejected in ('23P01', 'P0003', '40001'), ('concurrent rejection', rejected)
        assert not stored_version(admin, overlapping['versi_id'])
        # Retrying the losing date range with the *current* revision must still reject its overlap.
        try:
            contender.execute(WRITE, sql_args(rule, dict(overlapping, revisi='2')))
        except psycopg.Error as exc:
            assert exc.sqlstate == '23P01', ('overlap on same inclusive day', exc.sqlstate)
        else:
            raise AssertionError('fresh revision permitted overlap')
    assert admin.execute('SELECT count(*) FROM lajur.versi_pajak WHERE pajak_id=%s', (rule,)).fetchone() == (2,)
    assert admin.execute('SELECT count(*) FROM lajur.audit_pajak WHERE pajak_id=%s', (rule,)).fetchone() == (2,)
    print('PASS overlapping writers on independent PostgreSQL connections, single winner and audit')


def company_switch(admin, actor_a, actor_b, ca, cb, rule, model):
    with admin.transaction():
        admin.execute("INSERT INTO lajur.keanggotaan VALUES (%s,%s,'admin',true)", (actor_a, cb))
        admin.execute("UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name='lajur_pilot_b'", (actor_a,))
    try:
        client = login('a')
        csrf = client.cookies['lajur_csrf']
        expect(submit(client, '/perusahaan', {'csrf': csrf, 'company': str(ca)}), 303)
        path = '/pajak/' + str(rule)
        assert model['nama'] in expect(client.get(path), 200).text
        expect(submit(client, '/perusahaan', {'csrf': csrf, 'company': str(cb)}), 303)
        before = fingerprint(admin, ('pajak', 'versi_pajak', 'audit_pajak'))
        expect(submit(client, path + '/versi', dict(model, csrf=csrf, versi_id=str(uuid4()))), 409)
        expect(submit(client, path + '/status', dict(csrf=csrf, company=str(ca), revisi='1', aktif='0')), 409)
        assert fingerprint(admin, ('pajak', 'versi_pajak', 'audit_pajak')) == before
        assert f'href="{path}"' not in expect(client.get('/pajak'), 200).text
        expect(submit(client, '/logout', {'csrf': csrf}), 303)
    finally:
        with admin.transaction():
            admin.execute("UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name='lajur_pilot_b'", (actor_b,))
            admin.execute('DELETE FROM lajur.keanggotaan WHERE pengguna_id=%s AND perusahaan_id=%s', (actor_a, cb))


def run():
    with fixture_settings(), real(**base, autocommit=True) as admin:
        assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone() == ('postgres','180007')
        client = TestClient(app, base_url=origin)
        expect(client.get('/health'), 200)
        admin.execute('GRANT USAGE ON SEQUENCE lajur.pajak_nomor_seq TO lajur_pilot_a')
        try:
            expect(client.get('/health'), 503)
        finally:
            admin.execute('REVOKE USAGE ON SEQUENCE lajur.pajak_nomor_seq FROM lajur_pilot_a')
        expect(client.get('/health'), 200)
        before = fingerprint(admin, LEGACY)
        (ca, actor_a), (cb, actor_b) = admin.execute(
            'SELECT perusahaan_id,pengguna_id FROM lajur.prinsipal ORDER BY role_name').fetchall()
        browser_checks()
        a, b = login('a'), login('b')
        model = form(a.cookies['lajur_csrf'], ca)
        rule = uuid4()
        path = '/pajak/' + str(rule)
        write = path + '/versi'
        expect(submit(a, write, dict(model, csrf='invalid')), 403)
        expect(a.post(write, json={}, headers={'Origin':origin}), 415)
        expect(a.post(write, content=b'x' * 66000,
                      headers={'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'}), 413)
        expect(a.post(write, data=model,headers={'Origin':'https://different.invalid'}), 403)
        wrong_date = expect(submit(a, write, dict(model, sampai='2017-12-31')), 422)
        assert model['nama'] in wrong_date.text and '2017-12-31' in wrong_date.text
        for changes in (dict(penyebut='0'), dict(tarif='-1'), dict(akun='1110'), dict(akun='2000'), dict(akun='2293'),
                        dict(arah='beli'), dict(perlakuan='nol', tarif='1'),
                        dict(referensi='https://not-official.invalid/ppn')):
            expect(submit(a, write, dict(model, **changes)), 422)
        assert not stored_version(admin, model['versi_id'])

        for _ in range(2):
            response = expect(submit(a, write, model), 303)
            assert response.headers['location'] == path
        original = stored_version(admin, model['versi_id'])
        assert original == (ca, rule, date(2018,1,1), date(2018,12,31), 'terutang', Decimal('1'),
                            'nilai_lain', 11, 12, '2291', REFERENCE, 'Pasal contoh')
        assert admin.execute('SELECT revisi,pengguna_id FROM lajur.audit_pajak WHERE pajak_id=%s',
                             (rule,)).fetchall() == [(1,actor_a)]
        assert model['nama'] in expect(login('a').get(path), 200).text
        assert model['nama'] not in b.get(path).text
        assert f'href="{path}"' not in expect(b.get('/pajak'), 200).text
        other_model = form(b.cookies['lajur_csrf'], cb, arah='beli', akun='1291',
                           nama='Contoh pajak B', mulai='2018-01-01', sampai='')
        foreign_account = form(b.cookies['lajur_csrf'], cb, akun='2292')
        expect(submit(b, '/pajak/' + str(uuid4()) + '/versi', foreign_account), 422)
        other_rule = uuid4()
        expect(submit(b, '/pajak/' + str(other_rule) + '/versi', other_model), 303)
        assert stored_version(admin, other_model['versi_id'])[:2] == (cb, other_rule)
        assert admin.execute('SELECT pengguna_id FROM lajur.audit_pajak WHERE pajak_id=%s',
                             (other_rule,)).fetchone() == (actor_b,)

        reactivation_checks(b, admin, cb, other_rule, other_model)
        treatments(a, admin, ca)

        # Existing tax catalogs are append-only; a fresh revision cannot change prior rules.
        revised = dict(model, revisi='1', versi_id=str(uuid4()), mulai='2019-01-01', sampai='',
                       tarif='2', akun='')
        overlap = dict(revised, mulai='2018-12-31')
        expect(submit(a, write, overlap), 409)
        expect(submit(a, write, revised), 303)
        assert stored_version(admin, model['versi_id']) == original
        assert stored_version(admin, revised['versi_id'])[5] == Decimal('2')
        open_rule = stored_version(admin, revised['versi_id'])
        next_version = dict(revised, revisi='2', versi_id=str(uuid4()), mulai='2090-01-01')
        expect(submit(a, write, next_version), 409)
        expect(submit(a, write, dict(next_version, mulai='2020-01-01', gantikan_terbuka='1')), 409)
        expect(submit(a, write, dict(next_version, gantikan_terbuka='1')), 303)
        assert stored_version(admin, revised['versi_id']) == open_rule
        assert '2089-12-31' in expect(a.get(path), 200).text
        for revision, active in (('3','0'), ('4','1')):
            data = dict(csrf=model['csrf'], company=str(ca), revisi=revision, aktif=active)
            expect(submit(a, path + '/status', data), 303)
            if active == '0':
                active_list = expect(a.get('/pajak'), 200).text
                archived_list = expect(a.get('/pajak?status=arsip'), 200).text
                # Other synthetic rules deliberately share this display name.
                assert model['nama'] in active_list and f'href="{path}"' not in active_list
                assert f'href="{path}"' in archived_list
            else:
                assert f'href="{path}"' in expect(a.get('/pajak'), 200).text
                assert f'href="{path}"' not in expect(a.get('/pajak?status=arsip'), 200).text
        assert admin.execute('SELECT revisi,pengguna_id FROM lajur.audit_pajak WHERE pajak_id=%s ORDER BY revisi',
                             (rule,)).fetchall() == [(n,actor_a) for n in range(1,6)]

        # The authorized role can call catalog functions only; database history cannot be edited or deleted directly.
        with real(**dict(base, user='lajur_pilot_a',password=passwords['lajur_pilot_a']),autocommit=True) as limited:
            for dml in ('UPDATE lajur.versi_pajak SET tarif=5 WHERE id=%s', 'DELETE FROM lajur.versi_pajak WHERE id=%s'):
                try:
                    limited.execute(dml, (model['versi_id'],))
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError('runtime principal could rewrite VAT history')
            assert limited.execute('SELECT id FROM lajur.versi_pajak WHERE id=%s',
                                   (other_model['versi_id'],)).fetchall() == []
        assert stored_version(admin, model['versi_id']) == original

        # Witness atomicity when a real database constraint rejects audit insertion.
        admin.execute('ALTER TABLE lajur.audit_pajak ADD CONSTRAINT fixture_ppn_audit CHECK (revisi<>6) NOT VALID')
        try:
            with TestClient(app, base_url=origin, raise_server_exceptions=False, cookies=a.cookies) as check:
                failed = submit(check, path + '/status', dict(csrf=model['csrf'],company=str(ca),revisi='5',aktif='0'))
            assert 400 <= failed.status_code < 600
        finally:
            admin.execute('ALTER TABLE lajur.audit_pajak DROP CONSTRAINT fixture_ppn_audit')
        assert admin.execute('SELECT aktif,revisi FROM lajur.pajak WHERE id=%s',(rule,)).fetchone() == (True,5)

        admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s AND pengguna_id=%s", (ca,actor_a))
        try:
            expect(a.get('/pajak'),403)
            expect(submit(a, write, next_version),403)
            with real(**dict(base, user='lajur_pilot_a', password=passwords['lajur_pilot_a']), autocommit=True) as denied:
                try:
                    denied.execute(WRITE, sql_args(uuid4(), form('', ca, kode='VIEWER-DENIED')))
                except (psycopg.errors.InsufficientPrivilege, psycopg.errors.NoDataFound):
                    pass
                else:
                    raise AssertionError('viewer issued a new tax version')
            assert not admin.execute("SELECT FROM lajur.pajak WHERE kode='VIEWER-DENIED'").fetchall()
        finally:
            admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s AND pengguna_id=%s", (ca,actor_a))
        with patch.dict(os.environ, {'LAJUR_PAJAK_ENABLED':'0'}):
            expect(a.get('/pajak'),404)
            expect(submit(a, write, model),404)
            assert 'href="/pajak"' not in a.get('/draf').text
        company_switch(admin, actor_a, actor_b, ca, cb, rule, model)
        concurrent_overlaps(admin, ca)
        assert fingerprint(admin, LEGACY) == before
        print('PASS staff PPN catalog: direction/account, exact factor, immutable dated history, archive, actor audit and rollback')
        print('PASS tenant switching, role denial and unchanged ledger, accounts, contacts, products and units')


if __name__ == '__main__':
    if sys.argv[1:] == ['--accounts']:
        setup_accounts()
    elif sys.argv[1:] == ['--before']:
        missing_schema()
    elif not sys.argv[1:]:
        run()
    else:
        raise SystemExit(2)
