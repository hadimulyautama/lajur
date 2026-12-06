"""Order44-only PostgreSQL QA on the owned, loopback GitHub fixture.

Writes synthetic records through application writers; never a full suite or
hosted release approval. Unpinned runs deliberately stop after pin discovery.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from threading import Barrier
import time
from uuid import UUID, uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app import pasang_pilot, penawaran, pemesanan
from qa.penawaran.core_pg import table_fingerprints, fingerprint_digest

IMAGE = 'postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
ORDER_TABLES = {'nomor_pemesanan44', 'pemesanan44', 'versi_pemesanan44', 'item_pemesanan44'}
QUOTE_TABLES = {'nomor_penawaran43', 'penawaran43', 'versi_penawaran43', 'item_penawaran43'}


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def main():
    need(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('LAJUR_ORDER_QA_FIXTURE') == 'PS44_CORE_ONLY', 'GitHub order44 fixture only')
    need(not any(key.startswith('RAILWAY_') for key in os.environ), 'No Railway context permitted')
    container = os.environ['PG_CONTAINER']
    need(re.fullmatch('[0-9a-f]{64}', container) is not None, 'Exact fixture service container required')

    def docker(*args, input_data=None, timeout=90):
        options = dict(capture_output=True, text=True, timeout=timeout)
        if input_data is None:
            options['stdin'] = subprocess.DEVNULL
        else:
            options['input'] = input_data
        result = subprocess.run(['docker', *args], **options)
        need(result.returncode == 0, 'Disposable fixture command failed: ' + args[0])
        return result.stdout.strip()

    need(docker('inspect', '--format', '{{.Config.Image}}', container) == IMAGE, 'Wrong fixture image')
    temp = Path(os.environ['RUNNER_TEMP']).resolve()
    ca = Path(os.environ['LAJUR_QUOTE_QA_CA']).resolve()
    out = Path(os.environ['LAJUR_QUOTE_QA_OUT']).resolve()
    need(ca.is_relative_to(temp) and out.is_relative_to(temp), 'QA material must remain in disposable runner directory')
    out.mkdir(parents=True, exist_ok=True)
    base = dict(host='fixture-quote43.railway.internal', hostaddr='127.0.0.1', port=5432,
                dbname='postgres', sslmode='verify-full', sslrootcert=str(ca), connect_timeout=5,
                options='-c statement_timeout=45000 -c lock_timeout=10000 -c idle_in_transaction_session_timeout=60000')
    password = os.environ['LAJUR_QUOTE_QA_ADMIN_PASSWORD']
    passwords = [secrets.token_urlsafe(24) for _ in range(5)]
    report = dict(status='STARTED_ORDER44_SYNTHETIC_CORE', source_sha=os.environ['LAJUR_QUOTE_QA_SHA'], checks=[],
                  limits=['not full CI', 'not hosted data', 'not platform or migration-rollout approval',
                          'not independent browser or frozen cold-start/official-operator approval'])

    def write(name, value):
        (out / name).write_text(json.dumps(value, indent=2, default=str))

    def admin(database='postgres'):
        return psycopg.connect(**{**base, 'dbname': database}, user='postgres', password=password, autocommit=True)

    def actor(who='a', database='postgres'):
        return psycopg.connect(**{**base, 'dbname': database}, user='lajur_pilot_' + who, password=passwords[1 if who == 'a' else 2])

    def denied(call, states):
        states = {states} if isinstance(states, str) else set(states)
        try:
            call()
        except psycopg.Error as exc:
            need(exc.sqlstate in states, 'Unexpected denial SQLSTATE: ' + str(exc.sqlstate))
            return exc.sqlstate
        raise AssertionError('Expected SQL denial: ' + str(sorted(states)))

    with ExitStack() as resources:
        c = resources.enter_context(admin())
        need(c.execute("SELECT current_database(),current_setting('server_version_num')").fetchone() == ('postgres', '180007'), 'Native PG18.7 required')
        try:
            first, second, third = [(ROOT / 'migrations' / name).read_bytes() for name in ('0001_draf.sql', '0002_sesi_rekening.sql', '0003_jurnal.sql')]
            pasang_pilot.install(c, passwords, first, second, third)
            c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
            paths = sorted(p for p in (ROOT / 'migrations').glob('*.sql') if 4 <= int(p.name[:4]) <= 43)
            need(len(paths) == 40, 'Exact source registry4through43 required')
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner')
                c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
                for path in paths:
                    c.execute(path.read_text())
                    c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)', (path.stem, hashlib.sha256(path.read_bytes()).hexdigest()))
            quote_gate = importlib.import_module('app.penawaran_gate')
            order_gate = importlib.import_module('app.pemesanan_gate')
            stock_gate = importlib.import_module('app.formula_opsional_gate')
            system_gate = importlib.import_module('app.otomasi_perusahaan_gate')
            frozen43 = importlib.import_module('app.penawaran_startup43')
            catalogue_modules = {'order44': order_gate, 'quote43': quote_gate, 'stock34': stock_gate, 'system41': system_gate}

            def catalogues():
                return {name: c.execute(module.CATALOG).fetchone()[0] for name, module in catalogue_modules.items() if name != 'order44'}

            baseline_rows, baseline_catalogues = table_fingerprints(c), catalogues()
            need(len(baseline_rows) == 102 and quote_gate.ready(c), 'Baseline43 is not exact and ready')
            need(frozen43.expected_system_catalogue(c) == baseline_catalogues['system41'], 'Frozen startup43 baseline mismatch')
            path = ROOT / 'migrations' / '0044_pemesanan.sql'
            migration_sha = hashlib.sha256(path.read_bytes()).hexdigest()
            with c.transaction(force_rollback=True):
                c.execute('SET LOCAL ROLE lajur_pilot_owner')
                c.execute(path.read_text())
                c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)', (path.stem, migration_sha))
            need(table_fingerprints(c) == baseline_rows and catalogues() == baseline_catalogues, 'Rollback44 changed schema43 data or metadata')
            need(c.execute("SELECT to_regclass('lajur.pemesanan44')IS NULL AND to_regprocedure('lajur.simpan_pemesanan44(uuid,integer,uuid,text,text,jsonb,text,uuid)')IS NULL").fetchone() == (True,), 'Rollback44 left footprint')
            write('ROLLBACK44-REPORT.json', dict(status='PASS_SYNTHETIC_ROLLBACK44_TO43', tables=102,
                  canonical_sha256=fingerprint_digest(baseline_rows), catalogue_identical=True))
            report['checks'].append('migration44-rollback-keeps43-rows-metadata-and-footprint')
            if order_gate.pinned():
                from operator_pg import rehearse
                c, recovery = rehearse(docker=docker,container=container,connection=c,reopen=admin,resources=resources,base=base,out=out,root=ROOT)
                report['operator_recovery']=recovery
                report['checks'].append('native-operator44-cold-start-backup-restore-signal-recovery-and-replay')
            else:
                with c.transaction():
                    c.execute('SET LOCAL ROLE lajur_pilot_owner')
                    c.execute(path.read_text())
                    c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)', (path.stem, migration_sha))
            observed = {name: c.execute(module.CATALOG).fetchone()[0] for name, module in catalogue_modules.items()}
            pins = dict(status='DIAGNOSTIC_NOT_RELEASE_APPROVAL', migration_sha256=migration_sha,
                        before43=baseline_catalogues, after44=observed, expected_order=order_gate.EXPECTED,
                        pinned=order_gate.pinned(), tables=len(table_fingerprints(c)))
            write('PEMESANAN44-PINS.json', pins)
            need(len(table_fingerprints(c)) == 106, 'Order44 must add exactly four tables')
            if not order_gate.pinned():
                report['status'] = 'DISCOVERY_ONLY_UNPINNED_NOT_QA_PASS'
                raise AssertionError('Order44 pins not reviewed; discovery only, functional QA not started')
            need(order_gate.MIGRATION_SHA == migration_sha and observed['order44'] == order_gate.EXPECTED, 'Exact order44 pins mismatch')
            need(order_gate.ready(c), 'Installed order44 runtime chain not ready')
            for who, secret in [('identity', passwords[0]), ('a', passwords[1]), ('b', passwords[2])]:
                with psycopg.connect(**base, user='lajur_pilot_' + who, password=secret) as reader:
                    need(order_gate.ready(reader), 'Nonprivileged reader not ready: ' + who)
            async def check_async():
                for who, secret in [('identity', passwords[0]), ('a', passwords[1]), ('b', passwords[2])]:
                    async with await psycopg.AsyncConnection.connect(**base, user='lajur_pilot_' + who, password=secret) as reader:
                        need(await order_gate.async_ready(reader), 'Async reader not ready: ' + who)
            asyncio.run(check_async())
            report['checks'].append('pinned44-identity-a-b-sync-and-async-gate-ready')
            with c.transaction(force_rollback=True):
                c.execute('SET LOCAL ROLE lajur_pilot_owner')
                c.execute('GRANT EXECUTE ON FUNCTION lajur._snapshot_pemesanan44(uuid,jsonb,jsonb,uuid) TO PUBLIC')
                need(not order_gate.ready(c), 'Gate accepted tampered private ACL')
            need(order_gate.ready(c), 'Gate did not recover from rolled-back ACL tamper')
            report['checks'].append('private-acl-tamper-fails-closed-rollback-recovers')
            from app import pemesanan_startup44 as frozen44
            need(frozen44.expected_system_catalogue(c) == observed['system41'], 'Frozen44 startup did not accept reviewed catalogue')
            for corruption in ('missing', 'wrong-sha'):
                with c.transaction(force_rollback=True):
                    c.execute('SET LOCAL ROLE lajur_pilot_owner')
                    if corruption == 'missing':
                        c.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s', (frozen43.VERSION,))
                    else:
                        c.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s', ('0' * 64, frozen43.VERSION))
                    try:
                        frozen44.expected_system_catalogue(c)
                    except ValueError as exc:
                        need('Registry prasyarat Penawaran' in str(exc), 'Startup44 rejected wrong condition instead of prior43 registry')
                    else:
                        raise AssertionError('Startup44 accepted corrupt prerequisite43 registry: ' + corruption)
                need(frozen44.expected_system_catalogue(c) == observed['system41'] and order_gate.ready(c), 'Startup44 did not recover after prerequisite registry rollback')
            report['checks'].append('startup44-rejects-missing-and-wrong-prior43-registry-and-recovers')
            companies = dict(c.execute('SELECT role_name,perusahaan_id FROM lajur.prinsipal').fetchall())
            products, customers, taxes = {}, {}, {}
            for who in ('a', 'b'):
                with actor(who) as a:
                    a.execute('SELECT lajur.siapkan_akun_awal()')
                    customer, product, tax, version = [uuid4() for _ in range(4)]
                    a.execute('SELECT lajur.simpan_kontak(' + ','.join(['%s'] * 11) + ')', (customer, 0, ['pelanggan'], 'Pelanggan contoh ' + who, 'Perusahaan contoh', 'contoh@fixture.invalid', '', 'Alamat contoh', Jsonb({}), '', True))
                    a.execute('SELECT lajur.simpan_produk(' + ','.join(['%s'] * 16) + ')', (product, 0, 'PS-ITEM', 'Barang contoh', 'barang', 'Bahan', '', 'kg', True, True, Decimal('100'), None, None, None, True, Jsonb([])))
                    a.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,%s)', ('2291', 'PPN Keluaran sintetis', 'liabilitas', 'kredit', '2000'))
                    a.execute('SELECT lajur.tambah_versi_pajak(' + ','.join(['%s'] * 17) + ')', (tax, 0, 'PS-SYN11', 'PPN sintetis11', 'jual', version, '2026-01-01', None, 'terutang', Decimal('11'), 'umum', 1, 1, '2291', 'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021', 'SINTETIS, bukan penetapan pajak', False))
                    products[who], customers[who], taxes[who] = product, customer, (tax, version)
            # A second active customer in the SAME tenant catches source-customer
            # drift that tenant-only checks cannot detect. Seed before invariants.
            other_customer = uuid4()
            with actor() as a:
                a.execute('SELECT lajur.simpan_kontak(' + ','.join(['%s'] * 11) + ')', (other_customer, 0, ['pelanggan'], 'Pelanggan kedua contoh a', 'Perusahaan contoh', 'kedua@fixture.invalid', '', 'Alamat kedua', Jsonb({}), '', True))
            protected_before = table_fingerprints(c, ORDER_TABLES | QUOTE_TABLES)
            quote_expected = {key: value for key, value in table_fingerprints(c).items() if key in QUOTE_TABLES}

            def raw(who='a', **changes):
                value = dict(pelanggan=str(customers[who]), tanggal='2026-12-06', jatuh_tempo='', termin='Custom', referensi='', harga_termasuk_pajak=False, pesan='',
                             item=[dict(id=str(uuid4()), produk=str(products[who]), produk_revisi='1', deskripsi='Barang contoh', jumlah='1', satuan='kg', harga='100', diskon_jenis='persen', diskon='0', versi_ppn='')])
                value.update(changes)
                return pemesanan.normalize_input(value)

            def preview(root, rev, data, source=None, who='a'):
                with actor(who) as a:
                    return a.execute('SELECT lajur.pratinjau_pemesanan44(%s,%s,%s,%s)', (root, rev, Jsonb(data), source)).fetchone()[0]

            def save(root, rev, key, data, proposal, source=None, who='a', action=None):
                with actor(who) as a:
                    return a.execute('SELECT lajur.simpan_pemesanan44(' + ','.join(['%s'] * 8) + ')', (root, rev, key, action or ('buat' if rev == 0 else 'ubah'), 'dihapus' if action == 'hapus' else 'open', Jsonb(data), proposal['fingerprint'], source)).fetchone()[0]

            def quote_preview(root, rev, data):
                with actor() as a:
                    return a.execute('SELECT lajur.pratinjau_penawaran43(%s,%s,%s)', (root, rev, Jsonb(data))).fetchone()[0]

            def quote_save(root, rev, key, data, proposal, state='diterima'):
                with actor() as a:
                    return a.execute('SELECT lajur.simpan_penawaran43(' + ','.join(['%s'] * 7) + ')', (root, rev, key, 'buat' if rev == 0 else 'ubah', state, Jsonb(data), proposal['fingerprint'])).fetchone()[0]

            def order_only_unchanged():
                need(table_fingerprints(c, ORDER_TABLES | QUOTE_TABLES) == protected_before, 'Order changed canonical journal/stock/AR/payment/master state')
                need({key: value for key, value in table_fingerprints(c).items() if key in QUOTE_TABLES} == quote_expected, 'Order changed source quote data or counter')

            first_root, key = uuid4(), uuid4()
            first = raw()
            before_preview = table_fingerprints(c)
            proposal = preview(first_root, 0, first)
            need(table_fingerprints(c) == before_preview, 'Preview mutated business data or counters')
            event = save(first_root, 0, key, first, proposal)
            need(event == save(first_root, 0, key, first, proposal), 'Replay returned another event')
            denied(lambda: save(first_root, 0, key, dict(first, referensi='Payload berbeda'), proposal), 'P0003')
            edited = dict(first, referensi='Diperbaiki')
            edited['item'] = [dict(first['item'][0], jumlah='3.125001', harga='123.45')]
            edit_proposal = preview(first_root, 1, edited)
            edit_event = save(first_root, 1, uuid4(), edited, edit_proposal)
            versions = c.execute('SELECT id,revisi,asal_id,snapshot FROM lajur.versi_pemesanan44 WHERE akar_id=%s ORDER BY revisi', (first_root,)).fetchall()
            need(len(versions) == 2 and versions[0][0] == event and versions[1][0] == edit_event and versions[1][2] == event and versions[0][3] == proposal['snapshot'], 'Edit overwrote immutable source or broke chain')
            delete_key = uuid4()
            deleted = save(first_root, 2, delete_key, edited, edit_proposal, action='hapus')
            need(save(first_root, 2, delete_key, edited, edit_proposal, action='hapus') == deleted, 'Delete replay duplicated')
            need(c.execute('SELECT status FROM lajur.versi_pemesanan44 WHERE id=%s', (deleted,)).fetchone() == ('dihapus',), 'Delete not tombstone')
            denied(lambda: preview(first_root, 3, edited), 'P0003')
            order_only_unchanged()
            report['checks'] += ['standalone-create-edit-delete-immutable-chain', 'same-request-replay-identical-and-payload-mismatch-denied', 'delete-replay-no-number-or-journal-duplicate', 'deleted-order-not-editable']

            commercial = raw()
            commercial['item'][0].update(jumlah='3.125001', harga='123.45', diskon_jenis='nominal', diskon='10.25', versi_ppn=str(taxes['a'][1]))
            compare = preview(uuid4(), 0, commercial)['snapshot']
            quote_compare = quote_preview(uuid4(), 0, commercial)['snapshot']
            need({k: compare[k] for k in ('item', 'neto_minor', 'ppn_minor', 'total_minor')} == {k: quote_compare[k] for k in ('item', 'neto_minor', 'ppn_minor', 'total_minor')}, 'Order commercial calculation differs from shared quote core')
            need((compare['neto_minor'], compare['ppn_minor'], compare['total_minor']) == (37553, 4131, 41684), 'Independent six-decimal/nominal-discount/tax oracle failed')
            included = deepcopy(commercial)
            included['harga_termasuk_pajak'] = True
            ip = preview(uuid4(), 0, included)['snapshot']
            iq = quote_preview(uuid4(), 0, included)['snapshot']
            need((ip['neto_minor'], ip['ppn_minor'], ip['total_minor']) == (iq['neto_minor'], iq['ppn_minor'], iq['total_minor']), 'Included PPN differs')
            invalid = raw(); invalid['item'][0]['jumlah'] = '0.0000001'
            denied(lambda: preview(uuid4(), 0, invalid), '22023')
            report['checks'].append('shared-commercial-six-decimals-discount-tax-independent-oracle')
            order_only_unchanged()

            source_root, source_raw = uuid4(), raw()
            qp = quote_preview(source_root, 0, source_raw)
            source_version = quote_save(source_root, 0, uuid4(), source_raw, qp)
            quote_expected = {k: v for k, v in table_fingerprints(c).items() if k in QUOTE_TABLES}
            linked_root, linked_key = uuid4(), uuid4()
            linked_proposal = preview(linked_root, 0, source_raw, source_version)
            linked_event = save(linked_root, 0, linked_key, source_raw, linked_proposal, source_version)
            need(linked_proposal['snapshot']['asal_penawaran']['id'] == str(source_version) and linked_proposal['snapshot']['asal_penawaran']['snapshot'] == qp['snapshot'], 'Source snapshot/version not pinned')
            mapped = c.execute('SELECT id,sumber_akar,sumber_revisi,sumber_item FROM lajur.item_pemesanan44 WHERE akar_id=%s AND revisi=1', (linked_root,)).fetchall()
            need(mapped == [(UUID(source_raw['item'][0]['id']), source_root, 1, UUID(source_raw['item'][0]['id']))], 'Stable source item lineage absent')
            other_root = uuid4(); op = preview(other_root, 0, source_raw, source_version)
            denied(lambda: save(other_root, 0, uuid4(), source_raw, op, source_version), {'23505', 'P0003'})
            need(c.execute('SELECT count(*) FROM lajur.pemesanan44 WHERE asal_penawaran=%s', (source_version,)).fetchone() == (1,), 'Source version has multiple order roots')
            order_only_unchanged()
            source_edit = dict(source_raw, referensi='Penawaran diubah setelah order')
            qp2 = quote_preview(source_root, 1, source_edit)
            quote_save(source_root, 1, uuid4(), source_edit, qp2)
            quote_expected = {k: v for k, v in table_fingerprints(c).items() if k in QUOTE_TABLES}
            need(save(linked_root, 0, linked_key, source_raw, linked_proposal, source_version) == linked_event, 'Accepted-source replay revalidated current quote instead of original receipt')
            stored = c.execute('SELECT snapshot FROM lajur.versi_pemesanan44 WHERE id=%s', (linked_event,)).fetchone()[0]
            need(stored == linked_proposal['snapshot'], 'Quote edit silently changed order')
            denied(lambda: preview(uuid4(), 0, source_raw, source_version), 'P0003')
            linked_edit = dict(source_raw, pesan='Catatan pesanan')
            lep = preview(linked_root, 1, linked_edit, source_version)
            save(linked_root, 1, uuid4(), linked_edit, lep, source_version)
            denied(lambda: preview(linked_root, 2, linked_edit, None), 'P0003')
            customer_before = table_fingerprints(c)
            changed_customer = dict(linked_edit, pelanggan=str(other_customer))
            denied(lambda: preview(linked_root, 2, changed_customer, source_version), '22023')
            denied(lambda: save(linked_root, 2, uuid4(), changed_customer, lep, source_version), '22023')
            need(table_fingerprints(c) == customer_before, 'Rejected linked-order customer change wrote an order, counter or canonical table')
            report['checks'].append('linked-order-customer-cannot-change-to-another-active-same-tenant-customer')
            order_only_unchanged()
            report['checks'] += ['accepted-source-version-and-lineage-pinned', 'one-order-root-per-accepted-source-version', 'replay-after-quote-edit-is-original-receipt', 'later-quote-edit-does-not-update-order', 'source-immutable-on-order-edit']

            b_root, b_raw = uuid4(), raw('b')
            bp = preview(b_root, 0, b_raw, who='b'); save(b_root, 0, uuid4(), b_raw, bp, who='b')
            denied(lambda: preview(uuid4(), 0, source_raw, source_version, who='b'), '22023')
            denied(lambda: preview(uuid4(), 0, raw('b')), '22023')
            from app import pemesanan_read as reads
            for who, own, other in [('a', linked_root, b_root), ('b', b_root, linked_root)]:
                with actor(who) as reader:
                    reader.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                    need(reads.source(reader, own) is not None and reads.source(reader, other) is None, 'Cross-tenant order read')
                    need(reads.version(reader, own, 1) is not None and reads.history(reader, other) == [], 'Cross-tenant version/history read')
                    records = reads.listing(reader, 1)
                    need(any(row['id'] == own for row in records), 'Own order missing from list')
                    need(all(row['id'] != other for row in records), 'Other company order in list')
            denied_before = table_fingerprints(c)
            with actor() as a:
                denied(lambda: a.execute('UPDATE lajur.versi_pemesanan44 SET status=status'), '42501')
            membership = c.execute("SELECT p.pengguna_id,p.perusahaan_id,m.aktif FROM lajur.prinsipal p JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)WHERE p.role_name='lajur_pilot_a'").fetchone()
            try:
                c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE(pengguna_id,perusahaan_id)=(%s,%s)', membership[:2])
                denied(lambda: preview(uuid4(), 0, raw()), '42501')
                denied(lambda: save(linked_root, 0, linked_key, source_raw, linked_proposal, source_version), '42501')
            finally:
                c.execute('UPDATE lajur.keanggotaan SET aktif=%s WHERE(pengguna_id,perusahaan_id)=(%s,%s)', (membership[2], *membership[:2]))
            need(table_fingerprints(c) == denied_before, 'Denied/revoked operations changed orders or canonical data')
            order_only_unchanged()
            report['checks'] += ['two-tenant-source-read-history-list-isolation', 'raw-dml-denied', 'revoked-membership-denies-preview-and-replay-before-receipt']

            race_root, race_key, race_raw = uuid4(), uuid4(), raw()
            rp = preview(race_root, 0, race_raw)
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(lambda _: save(race_root, 0, race_key, race_raw, rp), range(2)))
            need(outcomes[0] == outcomes[1] and c.execute('SELECT count(*) FROM lajur.versi_pemesanan44 WHERE akar_id=%s', (race_root,)).fetchone() == (1,), 'Concurrent retry duplicated order')
            contenders = [dict(race_raw, referensi='Kiri'), dict(race_raw, referensi='Kanan')]
            proposals = [preview(race_root, 1, value) for value in contenders]
            barrier = Barrier(2)
            def compete(index):
                barrier.wait(timeout=10)
                try:
                    return ('saved', save(race_root, 1, uuid4(), contenders[index], proposals[index]))
                except psycopg.Error as exc:
                    need(exc.sqlstate == 'P0003', 'Concurrent CAS failed unexpectedly')
                    return ('stale', None)
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(compete, range(2)))
            need(sorted(row[0] for row in outcomes) == ['saved', 'stale'], 'Concurrent edit CAS did not yield one winner')
            need(c.execute('SELECT count(*) FROM lajur.versi_pemesanan44 WHERE akar_id=%s', (race_root,)).fetchone() == (2,), 'Concurrent CAS duplicated versions')
            order_only_unchanged()
            report['checks'] += ['concurrent-same-key-one-event', 'concurrent-distinct-key-same-base-edit-one-winner']

            concurrent_quote_root, concurrent_quote_raw = uuid4(), raw()
            concurrent_quote_preview = quote_preview(concurrent_quote_root, 0, concurrent_quote_raw)
            concurrent_quote_version = quote_save(concurrent_quote_root, 0, uuid4(), concurrent_quote_raw, concurrent_quote_preview)
            quote_expected = {k: v for k, v in table_fingerprints(c).items() if k in QUOTE_TABLES}
            source_roots, source_keys = [uuid4(), uuid4()], [uuid4(), uuid4()]
            source_proposals = [preview(root, 0, concurrent_quote_raw, concurrent_quote_version) for root in source_roots]
            counter_before = c.execute('SELECT terakhir FROM lajur.nomor_pemesanan44 WHERE perusahaan_id=%s AND tahun=2026', (companies['lajur_pilot_a'],)).fetchone()[0]
            source_barrier = Barrier(2)
            def compete_source(index):
                source_barrier.wait(timeout=10)
                try:
                    event = save(source_roots[index], 0, source_keys[index], concurrent_quote_raw, source_proposals[index], concurrent_quote_version)
                    return ('saved', str(event))
                except psycopg.Error as exc:
                    need(exc.sqlstate == '23505', 'Concurrent source uniqueness failed with unexpected SQLSTATE ' + str(exc.sqlstate))
                    return ('23505', None)
            with ThreadPoolExecutor(max_workers=2) as pool:
                source_outcomes = list(pool.map(compete_source, range(2)))
            need(sorted(value[0] for value in source_outcomes) == ['23505', 'saved'], 'Two different-key source creates did not produce exactly one winner')
            need(c.execute('SELECT count(*) FROM lajur.pemesanan44 WHERE asal_penawaran=%s', (concurrent_quote_version,)).fetchone() == (1,), 'Concurrent source creates wrote two roots')
            need(c.execute('SELECT count(*) FROM lajur.versi_pemesanan44 WHERE akar_id=ANY(%s::uuid[])', (source_roots,)).fetchone() == (1,), 'Concurrent source loser left a version')
            need(c.execute('SELECT terakhir FROM lajur.nomor_pemesanan44 WHERE perusahaan_id=%s AND tahun=2026', (companies['lajur_pilot_a'],)).fetchone() == (counter_before + 1,), 'Concurrent source loser consumed an order number')
            order_only_unchanged()
            report['checks'].append('concurrent-different-keys-same-accepted-source-one-root-one-number')

            # Writer43 holds the real source namespace until commit. Start the
            # order with an old proposal, observe it waiting, commit the quote
            # change, then require a stale-source refusal without order writes.
            qr, qraw = uuid4(), raw()
            qpr = quote_preview(qr, 0, qraw); qv = quote_save(qr, 0, uuid4(), qraw, qpr)
            stale_root = uuid4(); stale_proposal = preview(stale_root, 0, qraw, qv)
            qnext = dict(qraw, referensi='Sumber berubah bersamaan')
            qnp = quote_preview(qr, 1, qnext)
            with ThreadPoolExecutor(max_workers=1) as pool:
                with actor() as source_writer:
                    source_writer.execute('SELECT lajur.simpan_penawaran43(' + ','.join(['%s'] * 7) + ')', (qr, 1, uuid4(), 'ubah', 'diterima', Jsonb(qnext), qnp['fingerprint']))
                    future = pool.submit(denied, lambda: save(stale_root, 0, uuid4(), qraw, stale_proposal, qv), 'P0003')
                    deadline = time.monotonic() + 5
                    waited = False
                    while time.monotonic() < deadline:
                        if c.execute("SELECT EXISTS(SELECT FROM pg_stat_activity WHERE datname='postgres' AND usename='lajur_pilot_a' AND wait_event_type='Lock' AND query LIKE 'SELECT lajur.simpan_pemesanan44%%')").fetchone() == (True,):
                            waited = True
                            break
                        time.sleep(0.02)
                    need(waited, 'Order/source race did not observe the source advisory lock')
                future.result(timeout=15)
            quote_expected = {k: v for k, v in table_fingerprints(c).items() if k in QUOTE_TABLES}
            need(c.execute('SELECT count(*) FROM lajur.pemesanan44 WHERE id=%s', (stale_root,)).fetchone() == (0,), 'Stale source race wrote an order')
            order_only_unchanged()
            report['checks'].append('quote-edit-vs-order-create-source-lock-linearization')

            from browser_pg import run as run_browser
            browser_before=table_fingerprints(c)
            browser=run_browser(base,passwords,companies,products,customers,out)
            browser_after=table_fingerprints(c)
            browser_ignored=ORDER_TABLES|QUOTE_TABLES|{'sesi','percobaan_login'}
            need({k:v for k,v in browser_before.items()if k not in browser_ignored}=={k:v for k,v in browser_after.items()if k not in browser_ignored},'Browser CRUD changed a financial, stock, master or unrelated table')
            report['browser']=dict(status=browser['status'],checks=len(browser['checks']),connections_closed=browser['connections_closed'],unchanged_noncommercial_tables=len(browser_after)-len(browser_ignored))
            report['checks'].append('browser-real-auth-create-edit-delete-source-cancel-desktop-mobile-both-themes')
            canonical = table_fingerprints(c)
            restore_name = 'order44_restore_' + uuid4().hex
            dump = '/tmp/' + restore_name + '.dump'
            created = False
            restored = dict(status='STARTED_SYNTHETIC_RESTORE', tables=len(canonical), rows_sha256=fingerprint_digest(canonical), dump_uploaded=False, cleanup=False)
            try:
                started = time.monotonic()
                docker('exec', '--user', 'postgres', container, 'pg_dump', '-w', '-U', 'postgres', '-h', '/var/run/postgresql', '-Fc', '-f', dump, '-d', 'postgres')
                restored['dump_seconds'] = round(time.monotonic() - started, 3)
                restored['dump_bytes'] = int(docker('exec', '--user', 'postgres', container, 'stat', '-c', '%s', '--', dump))
                docker('exec', '--user', 'postgres', container, 'createdb', '-w', '-U', 'postgres', '-h', '/var/run/postgresql', '-T', 'template0', '--', restore_name)
                created = True
                started = time.monotonic()
                docker('exec', '--user', 'postgres', container, 'pg_restore', '-w', '-U', 'postgres', '-h', '/var/run/postgresql', '--exit-on-error', '--single-transaction', '-d', restore_name, dump)
                restored['restore_seconds'] = round(time.monotonic() - started, 3)
                c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(restore_name)))
                c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b').format(sql.Identifier(restore_name)))
                with admin(restore_name) as restored_db:
                    need(table_fingerprints(restored_db) == canonical, 'Restored canonical data differs')
                    need({name: restored_db.execute(module.CATALOG).fetchone()[0] for name, module in catalogue_modules.items()} == observed, 'Restored catalogues differ')
                for who, own, other in [('a', linked_root, b_root), ('b', b_root, linked_root)]:
                    with actor(who, restore_name) as reader:
                        need(order_gate.ready(reader), 'Restored runtime gate not ready')
                        need(reads.source(reader, own) is not None and reads.source(reader, other) is None, 'Restored tenant isolation differs')
                restored.update(status='PASS_SYNTHETIC_DUMP_RESTORE', all_rows_and_catalogues_identical=True, two_tenant_views_identical=True)
            finally:
                if created:
                    docker('exec', '--user', 'postgres', container, 'dropdb', '-w', '-U', 'postgres', '-h', '/var/run/postgresql', '--', restore_name)
                docker('exec', '--user', 'postgres', container, 'rm', '-f', '--', dump)
                need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)', (restore_name,)).fetchone() == (True,), 'Restore database not cleaned')
                restored['cleanup'] = True
                write('RESTORE44-REPORT.json', restored)
            need(table_fingerprints(c) == canonical, 'Restore test changed source fixture')
            need(c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres' AND pid<>pg_backend_pid()").fetchone() == (0,), 'Fixture connection leaked')
            report['checks'] += ['native106-table-dump-restore-identical', 'restore-runtime-and-two-tenant-isolation', 'restore-temp-data-and-connections-cleaned']
            report.update(status='PASS_ORDER44_SYNTHETIC_CORE_NOT_RELEASE_APPROVAL', postgres='18.7', migration_sha256=migration_sha,
                          tables=106, pinned_runtime_ready=True, protected_noncommercial_tables_unchanged=True, browser_tested=False,
                          frozen_cold_start_tested=False, official_operator_tested=False)
        except BaseException as exc:
            if not report['status'].startswith('DISCOVERY_ONLY'):
                report['status'] = 'FAIL_ORDER44_SYNTHETIC_CORE'
            report['error_type'] = type(exc).__name__
            report['error'] = str(exc)
            raise
        finally:
            write('PEMESANAN44-CORE-REPORT.json', report)
    print(json.dumps(dict(status=report['status'], checks=len(report['checks']), source_sha=report['source_sha'])))


if __name__ == '__main__':
    main()
