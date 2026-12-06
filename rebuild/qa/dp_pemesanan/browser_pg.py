"""DP45 ordinary-browser journeys on the existing strict synthetic transport.

Only fixture transport is adapted by the shared harness. Authentication, CSRF,
company context, preview, writers, redirects and accounting remain real. This
module never seeds, resets or directly writes business data.
"""
from copy import deepcopy
import os
import re
from unittest.mock import patch
from uuid import UUID
import psycopg
from qa.penawaran.browser_pg import ORIGIN,need,run as commercial_run
BASE='/penjualan/pemesanan'


def run(base,passwords,companies,products,customers,out):
    need(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_DP_QA_FIXTURE')=='DP45_CORE_ONLY','Authorized DP45 disposable fixture only')
    def read(who,order,receipt=None):
        with psycopg.connect(**base,user='lajur_pilot_'+who,password=passwords[1 if who=='a'else 2])as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            headers=conn.execute('SELECT id,nomor FROM lajur.dp_pemesanan45 WHERE pesanan_id=%s ORDER BY tahun,urutan',(order,)).fetchall()
            versions=conn.execute('SELECT id,akar_id,revisi,aksi,snapshot,jurnal_id,pembalik_id,permintaan_id FROM lajur.versi_dp_pemesanan45 WHERE pesanan_id=%s AND(%s::uuid IS NULL OR akar_id=%s)ORDER BY akar_id,revisi',(order,receipt,receipt)).fetchall()
            journals=[j for row in versions for j in(row[5],row[6])if j]
            lines=conn.execute('SELECT jurnal_id,urutan,akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s::uuid[])ORDER BY jurnal_id,urutan',(journals,)).fetchall()if journals else[]
            numbers=conn.execute('SELECT jurnal_id,nomor,mesin FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(%s::uuid[])ORDER BY jurnal_id',(journals,)).fetchall()if journals else[]
            status=conn.execute('SELECT status FROM lajur.versi_pemesanan44 WHERE akar_id=%s ORDER BY revisi DESC LIMIT 1',(order,)).fetchone()
            return dict(headers=headers,versions=versions,lines=lines,numbers=numbers,status=status)
    def flow(*args):return _flow(*args,read_dp=read)
    # The shared harness changes only listed keys, so the DP feature flag is
    # inherited for this explicitly owned fixture; no worker is started.
    with patch.dict(os.environ,{'LAJUR_ORDER_QA_FIXTURE':'PS44_CORE_ONLY','LAJUR_DP_PEMESANAN_ENABLED':'1','LAJUR_NOMOR_JURNAL_ENABLED':'1'}):
        report=commercial_run(base,passwords,companies,products,customers,out,module='pemesanan',flow=flow)
    return report


def _flow(page,context,who,company,width,theme,customers,products,passwords,editor,ready,metrics,read_order,pictures,report,*,read_dp):
    def submit(form,selector='[data-dp-save]'):
        action=form.get_attribute('action')
        with page.expect_response(lambda r:r.url==ORIGIN+action and r.request.method=='POST')as response:form.locator(selector).click()
        return response.value.status
    def dp_editor():
        ready();form=page.locator('form[data-dp-editor][data-loading="0"]');need(form.count()==1,'Exactly one inline DP editor required');return form
    def dp_preview(amount):
        page.wait_for_function('''expected=>{const f=document.querySelector('form[data-dp-editor][data-loading="0"]');return !!f&&/^[a-f0-9]{64}$/.test(f.elements.namedItem('fingerprint')?.value||'')&&f.querySelector('[data-dp-impact]')?.textContent.includes(expected)}''',arg=amount)
    def fill_dp(form,amount,bank,reference):
        form.locator('[name=tanggal]').fill('06-12-2026')
        form.locator('[name=rekening]').select_option(bank)
        form.locator('[name=akun_uang_muka]').select_option('2301')
        form.locator('[name=jumlah]').fill(amount)
        form.locator('[name=referensi]').fill(reference)
    def balance(data,account):return sum(row[3]-row[4]for row in data['lines']if row[2]==account)
    response=page.goto(ORIGIN+BASE);need(response.status==401,'Signed-out order access not denied')
    page.goto(ORIGIN+'/login');page.get_by_label('Email',exact=True).fill('admin-'+who+'@contoh.invalid');page.get_by_label('Kata sandi',exact=True).fill(passwords[3 if who=='a'else 4]);page.get_by_role('button',name='Masuk ke Lajur',exact=True).click();page.wait_for_url(ORIGIN+'/draf')
    cookies={x['name']:x for x in context.cookies()}
    for name in('lajur_session','lajur_csrf'):need(name in cookies and cookies[name]['secure']and cookies[name]['httpOnly']and cookies[name]['sameSite']=='Strict','Auth cookie attributes lost')
    page.goto(ORIGIN+'/perusahaan');page.get_by_label('Perusahaan',exact=True).select_option(str(company));page.get_by_role('button',name='Masuk ke perusahaan',exact=True).click();page.wait_for_url(ORIGIN+'/draf')
    page.goto(ORIGIN+BASE);ready();page.get_by_role('link',name='Tambah Pemesanan',exact=True).click();form=editor()
    form.locator('[name=pelanggan]').select_option(str(customers[who]));form.locator('[name=tanggal]').fill('06-12-2026');form.locator('[name="item.0.produk"]').select_option(str(products[who]));form.locator('[name="item.0.jumlah"]').fill('1');form.locator('[name="item.0.harga"]').fill('1000000');form.locator('[name=referensi]').fill('DP-BROWSER-'+str(width)+'-'+theme)
    order=UUID(form.get_attribute('action').rsplit('/',1)[1]);order_url=ORIGIN+BASE+'/'+str(order)
    page.wait_for_function('''()=>/^[a-f0-9]{64}$/.test(document.querySelector('form[data-quote-editor] input[name=fingerprint]')?.value||'')''')
    need(submit(form,'[data-quote-save]')==303,'Order single Save did not redirect');page.wait_for_url(order_url);ready()
    need(read_dp(who,order)['headers']==[],'Order creation posted a DP')
    shortcut=page.get_by_role('link',name='Terima DP',exact=True)
    need(shortcut.count()==1 and shortcut.bounding_box()['y']<900,'Inline DP entry shortcut absent near order heading')
    shortcut.click();page.wait_for_function("()=>document.activeElement?.id==='dp-form'")
    need(page.url==order_url+'#dp-form','DP shortcut unexpectedly opened another page')
    metrics('dp-order-heading-shortcut-focuses-inline-form')
    form=dp_editor();need(form.locator('[name=rekening]').input_value()==''and form.locator('[name=akun_uang_muka]').input_value()=='','Accounts silently defaulted')
    need(page.locator('form form').count()==0,'DP editor nested a form')
    form.locator('[name=referensi]').fill('Batal tanpa catat');form.locator('[data-dp-cancel]').click();ready();need(read_dp(who,order)['headers']==[],'Opening or cancelling DP wrote a receipt')
    form=dp_editor();fill_dp(form,'0','1131','Nominal nol');key=form.locator('[name=permintaan]').input_value();receipt_a=UUID(form.get_attribute('action').split('/')[-2]);a_url=order_url+'/dp/'+str(receipt_a)
    need(submit(form)==422,'Zero DP was not rejected before posting');form=dp_editor();need(form.locator('[name=permintaan]').input_value()==key and form.locator('[name=jumlah]').input_value()=='0','Failed DP lost key/input');need(read_dp(who,order)['headers']==[],'Invalid DP allocated a number or journal')
    fill_dp(form,'300000','1131','DP A');dp_preview('Rp 300.000,00');metrics('dp-inline-form-valid-impact');page.screenshot(path=str(pictures/('dp-'+str(width)+'-'+theme+'-inline.png')),full_page=True)
    need(submit(form)==303,'DP A single Save did not redirect');page.wait_for_url(a_url);ready()
    first=read_dp(who,order,receipt_a);need(len(first['versions'])==1 and first['versions'][0][4]['sesudah']['jumlah_minor']==30000000,'DP A SQL amount/version differs');need(re.fullmatch('DPJ-2026-[0-9]{6,}',first['headers'][0][1]),'DP document number missing');need(all(n[2]=='DPJ'and n[1].startswith('LJ-DPJ-')for n in first['numbers']),'DP journal has wrong engine/number')
    for _,number,engine in first['numbers']:need(number in page.locator('#main-content').inner_text(),'Stored LJ-DPJ number absent from receipt UI')
    need(page.get_by_role('link',name='Ubah DP',exact=True).bounding_box()['y']<900,'DP actions not discoverable near receipt heading')
    metrics('dp-active-detail-actions-and-journal-number');page.screenshot(path=str(pictures/('dp-'+str(width)+'-'+theme+'-detail.png')),full_page=True)
    page.goto(order_url);form=dp_editor();fill_dp(form,'200000','1132','DP B');receipt_b=UUID(form.get_attribute('action').split('/')[-2]);b_url=order_url+'/dp/'+str(receipt_b);dp_preview('Rp 500.000,00');need(submit(form)==303,'DP B did not redirect');page.wait_for_url(b_url);ready()
    both=read_dp(who,order);need(balance(both,'1131')==30000000 and balance(both,'1132')==20000000 and balance(both,'2301')==-50000000,'Two DP cash/liability oracle failed');need(both['status']==('open',),'DP changed fulfilment status');need(len(both['headers'])==2,'Two DP receipts not separate')
    b_original=deepcopy(read_dp(who,order,receipt_b))
    # Direct GET to a hidden destructive destination must explain the guard,
    # not expose a form that is guaranteed to fail only after a click.
    readonly_before=(deepcopy(read_dp(who,order)),deepcopy(read_order(who,order)))
    response=page.goto(order_url+'/hapus');need(response.status==200,'Blocked order-delete GET did not render its explanation');ready()
    delete_copy=page.locator('#main-content').inner_text()
    need('DP'in delete_copy and'tidak mengembalikan dana'in delete_copy,'Blocked order-delete GET has no meaningful DP explanation')
    need(page.locator('form[data-quote-delete]').count()==0,'Blocked order-delete GET still exposes a destructive form')
    need((read_dp(who,order),read_order(who,order))==readonly_before,'Blocked delete GET mutated order or DP')
    # Feature pause controls writes. Existing records and their source remain
    # readable through ordinary GET; there is no POST or hidden-endpoint bypass.
    with patch.dict(os.environ,{'LAJUR_DP_PEMESANAN_ENABLED':'0'}):
        response=page.goto(order_url);need(response.status==200,'Paused DP hid order detail');ready()
        copy=page.locator('#main-content').inner_text()
        need('DP diterima'in copy and'Rp 500.000,00'in copy,'Paused DP hid its balance summary')
        for _,number in both['headers']:need(page.get_by_role('link',name=number,exact=True).count()==1,'Paused DP hid a receipt history link')
        need(page.locator('form[data-dp-editor]').count()==0,'Paused DP still exposes inline receipt entry')
        metrics('dp-paused-order-summary-history-readable')
        response=page.goto(b_url);need(response.status==200,'Paused DP hid existing receipt detail');ready()
        need('DP B'in page.locator('#main-content').inner_text()and'dijeda'in page.locator('#main-content').inner_text(),'Paused receipt has no record/reason')
        need(page.get_by_role('link',name='Ubah DP',exact=True).count()==0 and page.get_by_role('link',name='Hapus DP',exact=True).count()==0,'Paused receipt still exposes mutation actions')
        need(page.locator('form[data-dp-editor],form[data-dp-delete]').count()==0,'Paused receipt exposes a write form')
        metrics('dp-paused-receipt-detail-readable-no-mutation-actions')
        need((read_dp(who,order),read_order(who,order))==readonly_before,'Paused read-only navigation mutated order or DP')
    report['checks'].append(dict(case='dp-direct-order-delete-explained-and-paused-history-readonly',width=width,theme=theme,
                                 direct_delete_form_absent=True,paused_summary_and_receipts_visible=True,paused_mutation_forms_absent=True,no_post_or_mutation=True))
    page.goto(order_url);ready();need('Sisa nilai pesanan'in page.locator('#main-content').inner_text()and'Sisa tagihan'not in page.locator('.dp-ui').first.inner_text(),'Advance mislabeled as invoice debt');need(page.get_by_role('link',name='Hapus Pemesanan',exact=True).count()==0,'Delete order advertised with positive DP');metrics('dp-two-receipts-order-summary');page.screenshot(path=str(pictures/('dp-'+str(width)+'-'+theme+'-summary.png')),full_page=True)
    page.goto(a_url);ready();page.get_by_role('link',name='Ubah DP',exact=True).click();form=dp_editor();need(form.locator('[name=tanggal]').get_attribute('type')=='hidden','Correction allows changing source date');form.locator('[name=rekening]').select_option('1133');form.locator('[name=jumlah]').fill('250000');dp_preview('Rp 450.000,00');metrics('dp-correction-before-after');page.screenshot(path=str(pictures/('dp-'+str(width)+'-'+theme+'-edit.png')),full_page=True)
    need(submit(form)==303,'DP correction did not redirect');page.wait_for_url(a_url);ready();edited=read_dp(who,order,receipt_a);need(len(edited['versions'])==2 and edited['versions'][0]==first['versions'][0],'Correction overwrote original receipt');need(edited['versions'][-1][6]is not None and edited['versions'][-1][5]is not None,'Correction missing linked mirror/replacement');need(read_dp(who,order,receipt_b)==b_original,'Editing A changed B')
    now=read_dp(who,order);need(balance(now,'1131')==0 and balance(now,'1133')==25000000 and balance(now,'1132')==20000000 and balance(now,'2301')==-45000000,'Correction balances differ')
    page.get_by_role('link',name='Hapus DP',exact=True).click();ready();page.locator('form[data-dp-delete]').get_by_role('link',name='Batal',exact=True).click();ready();need(read_dp(who,order,receipt_a)==edited,'Delete confirmation/Cancel mutated DP')
    page.get_by_role('link',name='Ubah DP',exact=True).click();form=dp_editor();form.locator('[name=jumlah]').fill('300000');form.locator('[name=rekening]').select_option('1131');dp_preview('Rp 500.000,00');need(submit(form)==303,'Second edit did not redirect');page.wait_for_url(a_url);ready();need(len(read_dp(who,order,receipt_a)['versions'])==3,'Second edit missing audit version')
    page.get_by_role('link',name='Hapus DP',exact=True).click();ready();need('bukan pengembalian uang'in page.locator('#main-content').inner_text(),'Delete confused with refund');need(submit(page.locator('form[data-dp-delete]'),'button[type=submit]')==303,'DP Hapus did not redirect');page.wait_for_url(a_url);ready();deleted=read_dp(who,order,receipt_a);need(len(deleted['versions'])==4 and deleted['versions'][-1][3]=='hapus'and deleted['versions'][-1][4]['sesudah']['jumlah_minor']==0,'Hapus did not keep immutable zero-effective chain');need(page.get_by_role('link',name='Ubah DP',exact=True).count()==0,'Deleted DP exposes Edit');need(read_dp(who,order,receipt_b)==b_original,'Deleting A changed B')
    final=read_dp(who,order);need(balance(final,'1131')==0 and balance(final,'1133')==0 and balance(final,'1132')==20000000 and balance(final,'2301')==-20000000,'Delete mirror balances differ');metrics('dp-deleted-receipt-audit');page.screenshot(path=str(pictures/('dp-'+str(width)+'-'+theme+'-deleted.png')),full_page=True)
    report['checks'].append(dict(case='dp-real-login-inline-zero-denial-two-receipts-edit-second-edit-cancel-delete',width=width,theme=theme,receipt_a_versions=4,receipt_b_versions=1,remaining_dp_minor=20000000,original_immutable=True,other_receipt_unchanged=True,fulfilment_unchanged=True))
    page.goto(ORIGIN+'/keluar');page.get_by_role('button',name='Keluar',exact=True).click();page.wait_for_url(ORIGIN+'/login');need(not any(x['name']in('lajur_session','lajur_csrf')for x in context.cookies()),'Logout did not clear auth')
