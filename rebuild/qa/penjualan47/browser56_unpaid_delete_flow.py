"""Source-only supplemental actual UI journey. Import does not launch anything.

Root must supply explicit launch handoff, fresh baseline observer and independently
reviewed HPP plus read-only invoice journal-link proof. No DB setup, ACL, hidden
CTA navigation, direct financial API/POST, retry or fixture cleanup lives here.
"""
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID
import re
from browser56_flow_helpers import FlowEvidence

BASE = '/penjualan/barang'


def run(page, context, model, helpers, read_observer):
    if (model.get('who'), model.get('width')) != ('a', 390):
        raise ValueError('Only reviewed additional A390 case')
    if model.get('launch_scope') != 'root-approved-new-unpaid-invoice-only':
        raise ValueError('Separate launch handoff required; source readiness is not permission')
    proof = model.get('hpp_proof') or {}
    cost = model.get('expected_hpp_minor')
    if type(cost) is not int or cost <= 0 or not proof.get('evidence') or proof.get('quantity') != '1':
        raise ValueError('Independent post-return FIFO one-kg HPP proof required')
    invoice_proof = helpers.get('invoice_proof')
    if not callable(invoice_proof):
        raise ValueError('Read-only current invoice/journal/reversal proof helper required')
    origin = model['origin'].rstrip('/')
    day = date.fromisoformat(model['day'])
    ev = FlowEvidence(page, origin, Path(model['out']), handoff=model['handoff'], observer=read_observer)
    ids = {k: model[k] for k in ('who', 'width', 'company', 'product', 'warehouse')}
    accounts = model['accounts']

    def need(ok, why):
        if not ok:
            raise AssertionError(why)

    def ready():
        helpers['ready'](page)

    def goto(path):
        response = page.goto(origin + path)
        need(response is not None and response.status == 200, 'GET failed ' + path)
        ready()

    def click(label):
        link = page.locator('#main-content').get_by_role('link', name=label, exact=True)
        need(link.count() == 1 and link.is_visible(), 'Expected visible unique action ' + label)
        link.click()
        ready()

    invoice_committed = False

    def state():
        scope = dict(ids)
        if not invoice_committed:
            scope.pop('invoice', None)
        return read_observer(scope)

    def immutable(before, after):
        for ident, digest in before['journal_hashes'].items():
            need(after['journal_hashes'].get(ident) == digest, 'Original journal changed ' + ident)

    def input_value(form, name, value, select=False):
        locator = form.locator('[name="' + name + '"]')
        need(locator.count() == 1, 'Missing unique actual form field ' + name)
        if select:
            locator.select_option(str(value))
        else:
            locator.fill(str(value))

    def confirmation():
        f = page.locator('form').filter(has=page.get_by_role('button', name='Hapus Faktur', exact=True))
        need(f.count() == 1, 'Expected real invoice delete confirmation')
        return f

    # Genuine login and company picker; no manufactured cookie or auth override.
    denied = page.goto(origin + BASE)
    need(denied.status == 401, 'New browser must start signed out')
    page.goto(origin + '/login')
    page.get_by_label('Email', exact=True).fill(model['login']['email'])
    page.get_by_label('Kata sandi', exact=True).fill(model['login']['password'])
    page.get_by_role('button', name='Masuk ke Lajur', exact=True).click()
    page.wait_for_url(origin + '/draf')
    goto('/perusahaan')
    page.get_by_label('Perusahaan', exact=True).select_option(str(model['company']))
    page.get_by_role('button', name='Masuk ke perusahaan', exact=True).click()
    page.wait_for_url(origin + '/draf')
    ready()
    # Includes native delta22's other SKU ledger events, not an older fitted sum.
    baseline = state()
    need(Decimal(baseline['stock']['quantity']) == Decimal('5.5'), 'Existing A390 stock differs; stop')
    ev.record('fresh-post-delta-baseline', status='PASS_READONLY', stock=baseline['stock'], ledger=baseline['ledger'], hpp_proof=proof)
    goto(BASE)
    click('Tambah Faktur Barang')
    form = ev.ready_form('form[data-invoice-editor]')
    need(form.locator('[name=mode]').input_value() == 'langsung', 'Not new independent direct invoice')
    input_value(form, 'pelanggan', model['customer'], True)
    input_value(form, 'tanggal', day.strftime('%d-%m-%Y'))
    input_value(form, 'jatuh_tempo', (day + timedelta(days=30)).strftime('%d-%m-%Y'))
    input_value(form, 'referensi', 'Pemeriksaan Hapus faktur belum dibayar')
    input_value(form, 'akun_piutang', accounts['receivable'], True)
    input_value(form, 'gudang', model['warehouse'], True)
    input_value(form, 'item.0.produk', model['product'], True)
    input_value(form, 'item.0.satuan', 'kg', True)
    input_value(form, 'item.0.jumlah', '1')
    input_value(form, 'item.0.harga', '20000')
    input_value(form, 'item.0.diskon', '0')
    input_value(form, 'item.0.versi_ppn', '', True)
    input_value(form, 'item.0.akun_pendapatan', accounts['revenue'], True)
    need(form.locator('[data-invoice-dp-row]').count() == 0, 'New direct invoice must not inherit DP')
    matches = re.findall(r'[0-9a-fA-F-]{36}', form.get_attribute('action') or '')
    need(len(matches) == 1, 'Expected one new form UUID')
    ids['invoice'] = str(UUID(matches[0]))
    ev.fresh_preview('form[data-invoice-editor]', '[data-invoice-save]')
    need(state() == baseline, 'Opening/previewing new invoice wrote business data')
    ev.save_once('new-unpaid-direct-invoice', form, '[data-invoice-save]')
    page.wait_for_url(origin + BASE + '/' + ids['invoice'])
    ready()
    invoice_committed = True
    created = state()
    need(Decimal(created['stock']['quantity']) == Decimal('4.5'), 'New invoice stock quantity wrong')
    need(created['stock']['value_minor'] == baseline['stock']['value_minor'] - cost, 'New invoice HPP wrong')
    expected = {accounts['receivable']: 2000000, accounts['revenue']: -2000000,
                accounts['inventory']: -cost, accounts['cogs']: cost}
    for code in set(baseline['ledger']) | set(created['ledger']) | set(expected):
        need(created['ledger'].get(code, 0) - baseline['ledger'].get(code, 0) == expected.get(code, 0), 'Creation ledger mismatch ' + code)
    need((int(created['position']['sisa_minor']), int(created['position']['kredit_minor'])) == (2000000, 0), 'New unpaid AR mismatch')
    immutable(baseline, created)
    original = invoice_proof(dict(ids))
    need(original['state'] == 'active' and original['journal_ids'] and not original['reversal_pairs'], 'New invoice journal proof invalid')
    metrics = {}
    for label in ('Ubah', 'Hapus'):
        link = page.locator('#main-content').get_by_role('link', name=label, exact=True)
        need(link.count() == 1 and link.is_visible(), 'Missing eligible ' + label)
        rect = link.bounding_box()
        need(rect and rect['height'] >= 44, 'Active target shorter than44px ' + label)
        metrics[label] = rect
    ev.capture_layout('unpaid-active-actions-390', 390)
    ev.record('unpaid-created', status='PASS_ORACLE', ids=dict(ids), active_target_metrics=metrics, invoice_proof=original)
    before_cancel = state()
    click('Hapus')
    cf = confirmation()
    ev.cancel('unpaid-delete-cancel', cf, 'a', dict(ids), before_cancel)
    ready()
    click('Hapus')
    cf = confirmation()
    input_value(cf, 'alasan', 'Transaksi contoh ini tidak terjadi; batalkan dengan jejak pembalik')
    before_preview = state()
    ev.record('delete-preview', status='PREVIEW_POST_PENDING', path=cf.get_attribute('action'))
    with page.expect_response(lambda r: r.request.method == 'POST' and r.url == origin + BASE + '/' + ids['invoice'] + '/hapus') as pending:
        cf.get_by_role('button', name='Tinjau dampak', exact=True).click()
    need(pending.value.status == 200, 'Delete preview did not render200; stop without retry')
    need(state() == before_preview, 'Delete preview changed business data')
    cf = confirmation()
    need(bool(re.fullmatch('[a-f0-9]{64}', cf.locator('[name=fingerprint]').input_value())), 'Missing canonical delete preview fingerprint')
    ev.save_once('delete-new-unpaid-only', cf, 'button[value=simpan]')
    page.wait_for_url(origin + BASE + '/' + ids['invoice'])
    ready()
    after = state()
    need(after['stock'] == baseline['stock'], 'Delete did not restore stock/value')
    for code in set(baseline['ledger']) | set(after['ledger']):
        need(after['ledger'].get(code, 0) == baseline['ledger'].get(code, 0), 'Delete did not restore ledger ' + code)
    need((int(after['position']['sisa_minor']), int(after['position']['kredit_minor'])) == (0, 0), 'Deleted invoice retains AR/credit')
    immutable(created, after)
    removed = invoice_proof(dict(ids))
    pairs = removed['reversal_pairs']
    need(removed['state'] == 'deleted', 'Invoice not deleted')
    need(len(pairs) == len(original['journal_ids']), 'Wrong reversal count')
    need({p['original'] for p in pairs} == set(original['journal_ids']), 'Missing original reversal relation')
    need(len({p['reversal'] for p in pairs}) == len(pairs), 'Reversal duplicated')
    need(set(original['journal_ids']) <= set(removed['journal_ids']), 'Original journal no longer reachable')
    need(after['business_digest'] != baseline['business_digest'], 'Audit/reversal records unexpectedly absent')
    ev.capture_layout('unpaid-deleted-audit-390', 390)
    ev.record('unpaid-delete-restore', status='PASS_ORACLE', stock=after['stock'], invoice_proof=removed, original_journals_immutable=True)
    ev.finish()
    return {'ids': ids, 'hpp_minor': cost, 'active_target_metrics': metrics, 'status': 'PASS_UNPAID_DELETE_CASE_ONLY'}
