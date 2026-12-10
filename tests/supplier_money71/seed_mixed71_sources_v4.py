"""V4 prepared for integrator review only; no connection without --execute-reviewed.
Append two synthetic unpaid sources through canonical public writers only.
Never resumes/retries writes automatically, creates masters, or sets cost policy.
"""
import argparse
import json
import re
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / 'docs/qa/paket-pemasok-lot71'
CID = '541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
DATABASE = 'lajur_supplier71_http_bcf0c53f266d'
MODULE = 'e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
SOURCE = '2ff657b498813897559031665e320dc70fb3a8c68cc7b6b411facf5e5fea5e86'
SUPPLIER = 'ab897c74-f20c-49d2-bb33-dd726747dd7f'
WAREHOUSE = '39f77301-3a3c-4d31-8172-19023901a794'
VALUE = 1000000  # minor: Rp10,000 per new invoice, one base unit each
WRITERS = frozenset(('simpan_pembelian_barang', 'simpan_dokumen_pembelian65',
                     'simpan_penerimaan_barang68', 'simpan_penyelesaian_pembelian69'))


class PrerequisiteRequired(RuntimeError):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-reviewed', action='store_true',
                        help='Integrator-only execution after this script is reviewed')
    parser.add_argument('--grni-account', default='',
                        help='Existing, legitimate GRNI account returned by public68 choices')
    parser.add_argument('--payable-account', default='2100',
                        help='Existing AP account returned by public69 choices')
    args = parser.parse_args()
    if not args.execute_reviewed:
        print('PREPARED_NOT_EXECUTED: review MIXED-SOURCES-SEED-V2-PLAN.md; no DB connection made.')
        return 0

    # No client construction, imports that open a session, or write at import time.
    from http_fixture_client import Client
    from native_client import literal
    out = FOLDER / 'MIXED-SOURCES-SEED-V4.json'
    if out.exists():
        raise RuntimeError('Receipt exists: reconcile its IDs; never rerun this seed automatically')
    previous_path = FOLDER / 'MIXED-SOURCES-SEED.json'
    previous_raw = previous_path.read_bytes()
    previous = json.loads(previous_raw)
    assert previous['status'] == 'STOP_PREREQUISITE_OR_RECONCILE_NO_RETRY'
    assert previous['current'] == 'periods' and previous['intents'] == [] and not previous.get('ids')
    assert previous['results']['before_journals']['count'] == 99
    previous_sha256 = __import__('hashlib').sha256(previous_raw).hexdigest()
    previous_v2_path = FOLDER / 'MIXED-SOURCES-SEED-V2.json'
    previous_v2_raw = previous_v2_path.read_bytes()
    previous_v2 = json.loads(previous_v2_raw)
    assert previous_v2['intents'] == [] and not previous_v2.get('ids')
    assert previous_v2['status'] == 'STOP_PREREQUISITE_OR_RECONCILE_NO_RETRY'
    assert previous_v2['current'] == 'warehouse_public68' and previous_v2['error_type'] == 'TypeError'
    assert previous_v2['results']['before_journals'] == previous['results']['before_journals']
    previous_v3_path = FOLDER / 'MIXED-SOURCES-SEED-V3.json'
    previous_v3_raw = previous_v3_path.read_bytes()
    previous_v3 = json.loads(previous_v3_raw)
    assert previous_v3['intents'] == [] and not previous_v3.get('ids')
    assert previous_v3['status'] == 'STOP_PREREQUISITE_OR_RECONCILE_NO_RETRY'
    assert previous_v3['results']['before_journals'] == previous['results']['before_journals']
    master_path = FOLDER / 'GRNI71-MASTER-SEED.json'
    master_raw = master_path.read_bytes()
    master = json.loads(master_raw)
    assert master['status'] == 'PASS_ONE_SYNTHETIC_GRNI_MASTER_NO_FINANCIAL_DELTA'
    assert master['before'] == master['after'] and master['after']['journals'] == 99
    assert master['account_after']['kode'] == args.grni_account == '2199'
    current = json.loads((FOLDER / 'HTTP-FIXTURE-CURRENT.json').read_text())
    runtime = json.loads((FOLDER / 'HTTP-RUNTIME-START.json').read_text())
    assert current['container'] == runtime['container'] == CID
    assert current['database'] == runtime['database'] == DATABASE
    assert current['module'][1] == runtime['module'][1] == MODULE
    assert runtime['source_sha256'] == SOURCE and runtime['workers_started'] is False
    c = Client()  # genuine lajur_pilot_a, network-none fixture, TLS verify-full
    assert c.identity['database'] == DATABASE and c.identity['module'] == MODULE
    day = c.identity['today']
    state = dict(status='STARTED_REVIEWED_SYNTHETIC_SETUP_V4', previous_receipt_sha256=previous_sha256, previous_v2_receipt_sha256=__import__('hashlib').sha256(previous_v2_raw).hexdigest(), previous_v3_receipt_sha256=__import__('hashlib').sha256(previous_v3_raw).hexdigest(), grni_master_receipt_sha256=__import__('hashlib').sha256(master_raw).hexdigest(), database=DATABASE,
                 module=MODULE, source_sha256=SOURCE, actor=c.identity['actor'],
                 company=c.identity['company'], wib_date=day, completed=[], results={},
                 intents=[], current=None, automatic_retry=False, master_writes=False,
                 policy_writes=False, private_function_calls=False)

    def save():
        tmp = out.with_suffix('.tmp')
        tmp.write_text(json.dumps(state, indent=2, default=str) + '\n')
        tmp.replace(out)

    def read_sql(q):
        # One genuine-principal, repeatable-read READ ONLY transaction per read.
        return c.metadata_batch([('value', q)])['value']

    def j(value):
        return literal(json.dumps(value, default=str)) + '::jsonb'

    def u(value):
        return literal(str(uuid.UUID(value))) + '::uuid'

    def read68(operation, **kw):
        p = dict(company_id=c.identity['company'], id=None, order_id=None,
                 q='', page=1, per_page=20, kind=None, selected=None) | kw
        return read_sql('SELECT lajur.baca_penerimaan_barang68(' + literal(operation) + ',' + j(p) + ')')

    def read69(operation, **kw):
        p = dict(company_id=c.identity['company'], id=None, document_kind=None,
                 account_kind=None, selected=None, q='', page=1, per_page=20, as_of=None) | kw
        return read_sql('SELECT lajur.baca_penyelesaian_pembelian69(' + literal(operation) + ',' + j(p) + ')')

    def read71(kind, **kw):
        p = dict(company_id=c.identity['company'], id=None, supplier_id=None,
                 document_kind=None, q='', page=1, per_page=100) | kw
        return read_sql('SELECT lajur.baca_uang_pemasok71(' + literal(kind) + ',' + j(p) + ')')

    def choices(reader, **kw):
        rows = []
        for page in range(1, 11):
            result = reader('choices', page=page, **kw)
            rows.extend(result['items'])
            if not result['more']:
                return rows
        raise PrerequisiteRequired('Choice catalogue exceeds bounded preflight; no write performed')

    def step(name, fn):
        state['current'] = name
        save()
        result = fn()
        state['results'][name] = result
        state['completed'].append(name)
        state['current'] = None
        save()
        return result

    def write_once(name, fn_name, sql_args, command, readback):
        assert fn_name in WRITERS
        intent = dict(name=name, function='lajur.' + fn_name, command=command,
                      state='INTENT_SAVED_BEFORE_ONE_PUBLIC_CALL')
        state['intents'].append(intent)
        save()
        try:
            result = c.sql('SELECT to_jsonb(lajur.' + fn_name + '(' + sql_args + '));')
        except Exception as error:
            # The call may have committed despite a lost client result. Read only;
            # do not issue a second write, even if this status read also fails.
            intent['state'] = 'STOP_RECONCILE_NO_RETRY'
            intent['error'] = str(error)[:2200]
            save()
            try:
                intent['readback_after_error'] = readback()
            except Exception as check_error:
                intent['readback_error'] = str(check_error)[:1800]
            save()
            raise
        intent.update(state='COMMIT_ACK_OBSERVED', result=result)
        save()
        intent['readback'] = readback()
        if intent['readback'] is None:
            raise RuntimeError('ACK has no matching official readback; stop and reconcile without retry')
        intent['state'] = 'COMMIT_AND_READBACK_OBSERVED'
        save()
        return result

    def journal_image(ids=None):
        where = '' if ids is None else ' WHERE id=ANY(ARRAY[' + ','.join(u(x) for x in ids) + ']::uuid[])'
        line_where = '' if ids is None else ' WHERE jurnal_id=ANY(ARRAY[' + ','.join(u(x) for x in ids) + ']::uuid[])'
        return read_sql("SELECT jsonb_build_object('count',(SELECT count(*)FROM lajur.jurnal" + where + "),"
                        "'ids',(SELECT coalesce(jsonb_agg(id ORDER BY id),'[]')FROM lajur.jurnal" + where + "),"
                        "'journal_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')::text)FROM lajur.jurnal z" + where + "),"
                        "'line_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.baris_jurnal z" + line_where + '))')

    def balances():
        return read_sql("SELECT jsonb_build_object('gl',(SELECT coalesce(jsonb_object_agg(z.akun,z.n::text),'{}')FROM"
                        "(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)z),"
                        "'stock',(SELECT coalesce(jsonb_object_agg(z.k,z.v),'{}')FROM(SELECT gudang_id::text||':'||produk_id::text k,"
                        "jsonb_build_object('quantity',sum(perubahan_jumlah)::text,'value',sum(perubahan_nilai)::text)v"
                        " FROM lajur.peristiwa_stok GROUP BY gudang_id,produk_id)z),"
                        "'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.aset_register z))")

    try:
        save()
        before = step('before_journals', journal_image)
        assert before == previous['results']['before_journals'], 'Exact baseline99 + journal/line digests must match V1'
        assert previous_path.read_bytes() == previous_raw, 'Preserve V1 receipt byte-for-byte'
        before_balances = step('before_balances', balances)
        advances_before = step('before_all_dp_sources', lambda: read71('advances'))
        invoices_before = step('before_all_supplier_invoices', lambda: read71('invoices', supplier_id=SUPPLIER))
        protected_dp = next(x for x in advances_before['items'] if
                            x['source']['advance_event_id'] == '7a1e0f76-98e3-46b8-a599-6b4cd4d68cf9')
        assert protected_dp['remaining_minor'] == '20000000'
        supplier_choices = step('supplier_public71', lambda: read71('suppliers', q='CV Integrasi Bank61'))
        supplier = next((x for x in supplier_choices['items'] if x['value'] == SUPPLIER), None)
        if not supplier:
            raise PrerequisiteRequired('Existing supplier missing from public71 active supplier catalogue')
        warehouse_choices = step('warehouse_public68', lambda: read68('choices', kind='warehouse', selected=WAREHOUSE))
        visible_warehouses = warehouse_choices['items'] + ([warehouse_choices['selected_extra']] if warehouse_choices.get('selected_extra') else [])
        if not any(x['value'] == WAREHOUSE for x in visible_warehouses):
            raise PrerequisiteRequired('Existing warehouse missing from public68 active choices')
        state['period_validation'] = 'Official public26/68/69 previews and writers validate open period; no direct period-table read.'
        state['cost_policy_note'] = 'No policy-table read or write; no costing method inferred; official previews fail closed on unmet prerequisites.'
        save()
        # Public68/69 choices expose warehouse/GRNI/AP, but not a product master
        # revision + full inventory profile. The established product/profile read
        # is legal only when existing grants allow SELECT on every joined table.
        catalogue_access = step('existing_catalogue_read_privileges', lambda: read_sql(
            "SELECT jsonb_build_object('product',has_table_privilege(current_user,'lajur.produk','SELECT'),"
            "'profile',has_table_privilege(current_user,'lajur.profil_persediaan','SELECT'),"
            "'account',has_table_privilege(current_user,'lajur.rekening','SELECT'))"))
        if not all(catalogue_access.values()):
            raise PrerequisiteRequired('Public68/69 have no product-revision/profile selector; existing SELECT grants are insufficient. Need an already authorized public product/profile reader; no private fallback or new privilege is used.')
        product = step('product_with_valid_profile', lambda: read_sql("SELECT to_jsonb(z)FROM(SELECT p.id,p.nama,p.revisi,p.dasar,f.akun_persediaan,f.akun_hpp"
            " FROM lajur.produk p JOIN lajur.profil_persediaan f ON(f.perusahaan_id,f.produk_id)=(p.perusahaan_id,p.id)"
            " JOIN lajur.rekening i ON(i.perusahaan_id,i.kode)=(f.perusahaan_id,f.akun_persediaan)"
            " JOIN lajur.rekening h ON(h.perusahaan_id,h.kode)=(f.perusahaan_id,f.akun_hpp)"
            " WHERE p.aktif AND p.dibeli AND p.jenis='barang' AND f.aktif AND i.aktif AND h.aktif"
            " AND i.kategori='aset'AND i.saldo_normal='debit'AND h.kategori='beban'AND h.saldo_normal='debit'"
            " AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=p.perusahaan_id AND ch.induk_kode IN(i.kode,h.kode)AND ch.aktif)"
            " ORDER BY p.id LIMIT 1)z"))
        if not product:
            raise PrerequisiteRequired('No existing active purchasable stock product with valid active leaf inventory/HPP profile')
        ap_choices = step('existing_ap_choices', lambda: choices(read69, account_kind='payable_account'))
        if args.payable_account not in {x['value'] for x in ap_choices}:
            raise PrerequisiteRequired('Requested existing AP account is absent from public69 payable choices')
        grni_choices = step('existing_grni_choices', lambda: choices(read68, kind='grni_account'))
        grni = args.grni_account
        if not grni:
            named = [x for x in grni_choices if re.search(r'grni|belum.*tagih|diterima.*tagih', x['label'], re.I)]
            if len(named) == 1:
                grni = named[0]['value']
            else:
                raise PrerequisiteRequired('Select an existing legitimate GRNI account from public68; no new account or unrelated liability is chosen')
        if grni not in {x['value'] for x in grni_choices} or grni == args.payable_account:
            raise PrerequisiteRequired('GRNI must be existing public68 choice distinct from AP')
        if product['akun_persediaan'] in (grni, args.payable_account):
            raise PrerequisiteRequired('Inventory account conflicts with GRNI/AP')
        ids = {k: str(uuid.uuid4()) for k in ('direct', 'direct_request', 'po', 'po_event', 'po_request',
               'line', 'receipt', 'receipt_event', 'receipt_request', 'invoice', 'invoice_event', 'invoice_request')}
        state.update(ids=ids, selected_grni=grni, selected_ap=args.payable_account)
        save()  # All identities exist on disk before the first write.
        tag = ids['po'][:8]
        raw = dict(tujuan='stok', pemasok=SUPPLIER, tanggal=day, berlaku_sampai='', nomor_pemasok='',
                   termin='', referensi='QA mixed71 source PO ' + tag, pesan='', item=[dict(
                   id=ids['line'], produk=product['id'], nama=product['nama'], jenis='', merek='', model='',
                   spesifikasi='', deskripsi='', jumlah='1', satuan=product['dasar'], harga='10000',
                   produk_revisi=str(product['revisi']), mode_pajak='tanpa_pajak', pajak_id='', versi_pajak='')])
        po_preview = step('preview_new_goods_po', lambda: read_sql("SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.pratinjau_dokumen_pengadaan67(" + u(ids['po']) + ",0,'pesanan'," + j(raw) + ',NULL::uuid)s)z'))
        raw['_pratinjau'] = po_preview['fingerprint']
        step('create_new_goods_po', lambda: write_once('new_goods_po', 'simpan_dokumen_pembelian65',
             ','.join(u(ids[k]) for k in ('po', 'po_event', 'po_request')) + ",0,'buat','pesanan'," + j(raw) + ",NULL::uuid,''",
             dict(document_id=ids['po'], event_id=ids['po_event'], request_id=ids['po_request'], input=raw),
             lambda: read68('order', id=ids['po'])))
        assert journal_image() == before and balances() == before_balances
        order = step('new_order_source_snapshot', lambda: read68('order', id=ids['po']))
        assert order['summary']['can_receive'] is True and len(order['items']) == 1
        line = order['items'][0]
        assert line['id'] == ids['line'] and Decimal(line['ratio_source']) == Decimal(line['ratio_base']) == 1

        receipt = dict(company_id=c.identity['company'], request_id=ids['receipt_request'], event_id=ids['receipt_event'],
                       receipt_id=ids['receipt'], revision=0, order_id=ids['po'], order_revision=order['summary']['revision'],
                       action='receive', reason='', fingerprint=None, input=dict(warehouse_id=WAREHOUSE, received_on=day,
                       delivery_number='QA-M71-' + tag, reference='QA mixed71 receipt ' + tag,
                       items=[dict(order_item_id=ids['line'], quantity='1')], recognition=dict(control_on=day,
                       grni_account=grni, evidence='Synthetic receipt and control, source snapshot base unit',
                       costs=[dict(order_item_id=ids['line'], unit_cost_minor=str(VALUE))])))
        # Detect explicit costing prerequisite through the official preview before
        # financial writes. No policy is invented if this or another preview fails.
        step('preflight_official_receipt_preview', lambda: read_sql('SELECT lajur.pratinjau_penerimaan_barang68(' + j(receipt) + ')'))
        direct_items = [dict(produk=product['id'], satuan=product['dasar'], jumlah='1', nilai=VALUE)]
        direct_args = ','.join((u(ids['direct']), u(WAREHOUSE), u(SUPPLIER), literal(day) + '::date',
                    literal(day) + '::date', 'NULL::date', literal('QA-M71-DIRECT-' + tag),
                    literal(args.payable_account), literal('QA mixed71 direct invoice ' + tag), j(direct_items)))
        direct_preview = step('preview_new_direct_invoice', lambda: read_sql("SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang(" + direct_args + ')s)z'))
        assert int(direct_preview['snapshot']['total']) == VALUE
        # direct_args contains literals/JSON commas; prepend only the two new args
        # after removing the one initial UUID expression, never split JSON fields.
        direct_tail = direct_args[len(u(ids['direct'])) + 1:]
        direct_call = u(ids['direct']) + ',' + u(ids['direct_request']) + ',' + literal(direct_preview['fingerprint']) + ',' + direct_tail
        def direct_status():
            return read_sql('SELECT to_jsonb(z)FROM(SELECT id,permintaan_id,total,jurnal_id,nomor,pemasok_id FROM lajur.pembelian_barang_stok WHERE id=' + u(ids['direct']) + ' AND permintaan_id=' + u(ids['direct_request']) + ')z')
        step('create_new_direct_invoice', lambda: write_once('direct_invoice', 'simpan_pembelian_barang', direct_call,
             dict(document_id=ids['direct'], request_id=ids['direct_request'], fingerprint=direct_preview['fingerprint'], input=direct_items), direct_status))
        direct_after = step('balances_after_direct', balances)

        preview68 = step('preview_receipt_after_direct', lambda: read_sql('SELECT lajur.pratinjau_penerimaan_barang68(' + j(receipt) + ')'))
        assert int(preview68['total_minor']) == VALUE
        receipt['fingerprint'] = preview68['fingerprint']
        step('create_new_receipt', lambda: write_once('receipt', 'simpan_penerimaan_barang68', j(receipt), receipt,
             lambda: read68('request', id=ids['receipt_request'])))
        stock_after_receipt = step('balances_after_receipt', balances)
        receipt_detail = step('receipt_source', lambda: read68('receipt', id=ids['receipt']))
        assert receipt_detail['summary']['status'] == 'recognized'
        source69 = step('invoice_source69', lambda: read69('source', id=ids['receipt'], document_kind='invoice'))
        invoice = dict(company_id=c.identity['company'], request_id=ids['invoice_request'], event_id=ids['invoice_event'],
                       document_id=ids['invoice'], revision=0, kind='invoice', action='create', reason='', fingerprint=None,
                       source={k: source69[k] for k in ('kind', 'document_id', 'version_id', 'revision')},
                       input=dict(kind='invoice', invoice_on=day, due_on=None, vendor_number='QA-M71-RECEIPT-' + tag,
                       payable_account=args.payable_account, reference='QA mixed71 receipt invoice ' + tag,
                       items=[dict(order_item_id=ids['line'], quantity='1')]))
        preview69 = step('preview_new_receipt_invoice', lambda: read_sql('SELECT lajur.pratinjau_penyelesaian_pembelian69(' + j(invoice) + ')'))
        assert int(preview69['total_minor']) == VALUE
        invoice['fingerprint'] = preview69['fingerprint']
        step('create_new_receipt_invoice', lambda: write_once('receipt_invoice', 'simpan_penyelesaian_pembelian69', j(invoice), invoice,
             lambda: read69('request', id=ids['invoice_request'])))
        after = step('after_journals', journal_image)
        after_balances = step('after_balances', balances)
        assert journal_image(before['ids']) == before, 'Existing99 journals/lines changed'
        assert after['count'] == 102
        assert read71('advances') == advances_before
        assert after_balances['assets'] == before_balances['assets']
        assert after_balances['stock'] == stock_after_receipt['stock'], 'Invoice must not add stock again'
        pair = WAREHOUSE + ':' + product['id']
        bpair = before_balances['stock'].get(pair, dict(quantity='0', value='0'))
        apair = after_balances['stock'][pair]
        assert Decimal(apair['quantity']) - Decimal(bpair['quantity']) == 2
        assert Decimal(apair['value']) - Decimal(bpair['value']) == VALUE * 2
        expected_delta = {product['akun_persediaan']: VALUE * 2, args.payable_account: -VALUE * 2}
        for account in set(before_balances['gl']) | set(after_balances['gl']):
            assert int(after_balances['gl'].get(account, '0')) - int(before_balances['gl'].get(account, '0')) == expected_delta.get(account, 0)
        all_invoices = step('source_inventory71', lambda: read71('invoices', supplier_id=SUPPLIER))
        new = [x for x in all_invoices['items'] if x['source']['document_id'] in (ids['direct'], ids['invoice'])]
        assert {x['source']['scope'] for x in new} == {'direct_goods', 'receipt_invoice'}
        assert all(x['remaining_minor'] == str(VALUE) and x['supplier']['value'] == SUPPLIER for x in new)
        old_after = [x for x in all_invoices['items'] if x['source']['document_id'] not in (ids['direct'], ids['invoice'])]
        assert old_after == invoices_before['items'], 'Old source invoice metadata/saldo changed'
        new_j = [x for x in after['ids'] if x not in before['ids']]
        sums = step('new_journals_balanced', lambda: read_sql("SELECT jsonb_agg(z)FROM(SELECT jurnal_id,sum(debit)::text debit,sum(kredit)::text kredit FROM lajur.baris_jurnal WHERE jurnal_id=ANY(ARRAY[" + ','.join(u(x) for x in new_j) + ']::uuid[])GROUP BY jurnal_id)z'))
        assert len(sums) == 3 and all(x['debit'] == x['kredit'] for x in sums)
        assert previous_path.read_bytes() == previous_raw, 'V1 receipt changed during V4'
        assert previous_v2_path.read_bytes() == previous_v2_raw, 'V2 receipt changed during V4'
        assert previous_v3_path.read_bytes() == previous_v3_raw, 'V3 receipt changed during V4'
        assert master_path.read_bytes() == master_raw, 'Master receipt changed during V4'
        state.update(status='PASS_APPEND_TWO_MIXED_SOURCE_INVOICES', current=None, new_sources=new,
                     note='Sources remain unpaid for integrator mixed-payment QA. No automatic cleanup/replay; previous99 journals and source DP preserved.')
        save()
        print(json.dumps(dict(status=state['status'],journals_before=99,journals_after=102,new_sources=new)))
        return 0
    except Exception as error:
        state['official_step_needing_review'] = state['current']
        state['cost_policy_action'] = 'No policy read/write or method selection; review original official preview/writer error and saved step.'
        state.update(status='STOP_PREREQUISITE_OR_RECONCILE_NO_RETRY', error_type=type(error).__name__,
                     error=str(error)[:3000], needs_integrator_review=True,
                     note='Do not rerun or add policy/master/ACL. Reconcile saved IDs and readbacks first; prior successful steps are retained.')
        save()
        print(json.dumps(dict(status=state['status'],current=state['current'],error_type=type(error).__name__,error=str(error)[:1500])))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
