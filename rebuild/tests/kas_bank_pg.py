"""Alur biaya tunai memakai klien HTTP dan PostgreSQL sekali pakai milik CI."""
from html.parser import HTMLParser
from uuid import uuid4

from fastapi.testclient import TestClient


class FormValues(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.values = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        field = dict(attrs)
        if tag == 'input' and field.get('type') == 'hidden':
            self.values[field.get('name')] = field.get('value')


def exercise(client, other, csrf, company_a, company_b, origin, admin):
    from app.main import app
    from app.kas_bank import rupiah
    headers = {'Origin': origin}
    def post(url, data):
        return client.post(url, data=data, headers=headers, follow_redirects=False)

    # Both tenants have the same chart and names; tenant selection must drive RLS.
    other_csrf = other.cookies.get('lajur_csrf')
    res = other.post('/akun/awal', data={'csrf':other_csrf,'company':str(company_b)},
                     headers=headers, follow_redirects=False)
    assert res.status_code == 303
    assert TestClient(app, base_url=origin).get('/kas-bank').status_code == 401
    first = client.get('/kas-bank')
    assert first.status_code == 200 and '100 mutasi terakhir' in first.text
    assert 'Rp125.000,00' in first.text and 'Draf Contoh' in first.text
    assert 'Belum ada mutasi yang diposting.' in other.get('/kas-bank').text
    form = client.get('/kas-bank/biaya')
    key = FormValues(form.text).values['key']
    payload = dict(company=str(company_a), csrf=csrf, key=key, sumber='1110', beban='5600',
                   jumlah='15.25', keterangan='Ongkos sintetis')
    url = '/kas-bank/biaya'
    assert post(url, dict(payload, company=str(company_b))).status_code == 409
    assert post(url, dict(payload, csrf='salah')).status_code == 403
    for patch in (dict(sumber='1200'),dict(beban='1100'),dict(sumber='1000'),dict(jumlah='0')):
        bad = post(url, dict(payload, **patch))
        assert bad.status_code == 422 and 'Ongkos sintetis' in bad.text
    assert admin.execute("SELECT count(*) FROM lajur.draf WHERE keterangan='Biaya tunai · Ongkos sintetis'").fetchone() == (0,)
    made = post(url,payload)
    assert made.status_code == 303
    draft = made.headers['location']
    retried = post(url,payload)
    assert retried.status_code == 303 and retried.headers['location'] == draft
    assert post(url,dict(payload,jumlah='18')).status_code == 422
    assert 'Ongkos sintetis' not in client.get('/kas-bank').text
    assert other.get(draft).status_code == 404
    detail = client.get(draft)
    fields = FormValues(detail.text).values
    submit = dict(company=str(company_a),csrf=csrf,revision=fields['revision'],
                  request_key=fields['request_key'],posting_date='2026-10-15')
    assert post(draft+'/posting',dict(submit,posting_date='2027-01-01')).status_code == 409
    admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(company_a,))
    try:
        assert post(draft+'/posting',submit).status_code == 409
    finally:
        admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(company_a,))
    assert admin.execute('SELECT count(*) FROM lajur.jurnal WHERE draf_id=%s',(draft.split('/')[-1],)).fetchone() == (0,)
    result = post(draft+'/posting',submit)
    assert result.status_code == 303
    assert post(draft+'/posting',submit).headers['location'] == result.headers['location']
    assert 'Ongkos sintetis' in client.get(result.headers['location']).text
    assert other.get(result.headers['location']).status_code == 404
    id_ = draft.split('/')[-1]
    assert admin.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(id_,)).fetchall() == [('5600',1525,0),('1110',0,1525)]
    assert admin.execute('SELECT count(*) FROM lajur.audit_posting WHERE jurnal_id=%s',(id_,)).fetchone() == (1,)
    kas = client.get('/kas-bank').text
    assert 'Ongkos sintetis' in kas and rupiah(12500000-1525) in kas and result.headers['location'] in kas
    assert 'Ongkos sintetis' not in other.get('/kas-bank').text
    # A general-journal offset must feed the very same ledger. A dedicated
    # linked cancellation workflow is outside this expense-draft slice.
    correction = post('/draf',dict(company=str(company_a),csrf=csrf,debit_account='1110',
                      credit_account='5600',amount='15.25',description='Koreksi contoh biaya tunai'))
    assert correction.status_code == 303
    correction_url = correction.headers['location']
    correct_fields = FormValues(client.get(correction_url).text).values
    correction_post = post(correction_url+'/posting',dict(submit,request_key=correct_fields['request_key'],
                           revision=correct_fields['revision']))
    assert correction_post.status_code == 303
    after = client.get('/kas-bank').text
    assert rupiah(12500000) in after and 'Koreksi contoh biaya tunai' in after
    assert 'Ongkos sintetis' in after
    # Moving value between cash accounts keeps the combined balance intact.
    transfer = post('/draf',dict(company=str(company_a),csrf=csrf,debit_account='1120',
                    credit_account='1110',amount='25.50',description='Transfer contoh kas kecil'))
    assert transfer.status_code == 303
    transfer_url = transfer.headers['location']
    transfer_fields = FormValues(client.get(transfer_url).text).values
    transfer_post = post(transfer_url+'/posting',dict(submit,request_key=transfer_fields['request_key'],
                         revision=transfer_fields['revision']))
    assert transfer_post.status_code == 303
    cash_page = client.get('/kas-bank').text
    assert '<td>1110</td><td>Kas</td><td>Rp124.974,50</td>' in cash_page
    assert '<td>1120</td><td>Kas Kecil</td><td>Rp25,50</td>' in cash_page
    ledger = client.get('/buku-besar').text
    assert '<td>1110</td><td>12501525</td><td>4075</td>' in ledger
    assert '<td>1120</td><td>2550</td><td>0</td>' in ledger
    assert '<td>5600</td><td>1525</td><td>1525</td>' in ledger
    assert 'Transfer contoh kas kecil' not in other.get('/kas-bank').text
    # Revoke a previously authenticated role. The private route cannot open a draft.
    admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s",(company_a,))
    try:
        assert client.get(url).status_code == 403
        assert post(url,dict(payload,key=str(uuid4()))).status_code == 403
    finally:
        admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s",(company_a,))
    print('PASS cash expense: draft replay, closed period, balanced canonical posting, cash balance, correction, tenant and role')
