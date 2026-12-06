"""Shipment46 user journeys through real auth/CSRF/ASGI/PostgreSQL.

Business writes occur only through visible application forms. The root supplies
fresh synthetic warehouse pairs initialized through existing public stock
writers; this runner neither seeds nor resets them. Inspection is read-only.
"""
from copy import deepcopy
from datetime import date,timedelta
from decimal import Decimal
import os
import re
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import UUID
import psycopg
from qa.penawaran.browser_pg import ORIGIN,need,run as commercial_run
ORDER='/penjualan/pemesanan'
BASE='/penjualan/pengiriman'


def run(base,passwords,companies,products,customers,warehouses,out):
    need(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_PENGIRIMAN_QA_FIXTURE')=='PENGIRIMAN46_CORE_ONLY','Authorized isolated shipment fixture only')
    need(set(products)=={'a','b'}and all((who,width)in warehouses for who in('a','b')for width in(1366,390)),'Explicit independent browser product/warehouse fixtures required')
    for who in('a','b'):
        for width in(1366,390):
            seed=warehouses[who,width]
            need(set(seed)>={'g1','g2','day'}and UUID(str(seed['g1']))!=UUID(str(seed['g2'])),'Distinct source and observer warehouses required')
            date.fromisoformat(seed['day'])
    def inspect(who,order,width):
        seed=warehouses[who,width]
        with psycopg.connect(**base,user='lajur_pilot_'+who,password=passwords[1 if who=='a'else 2])as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
            header=conn.execute('SELECT id,nomor FROM lajur.pengiriman46 WHERE pesanan_id=%s ORDER BY tahun,urutan',(order,)).fetchall()
            fields=('id','akar_id','revisi','asal_id','aksi','jumlah','jumlah_dasar','nilai','hpp','snapshot','jurnal_id','pembalik_id','sumber_id','permintaan_id')
            versions=[dict(zip(fields,row,strict=True))for row in conn.execute('SELECT '+','.join(fields)+' FROM lajur.versi_pengiriman46 WHERE pesanan_id=%s ORDER BY akar_id,revisi',(order,)).fetchall()]
            journals=[j for row in versions for j in(row['jurnal_id'],row['pembalik_id'])if j]
            lines=conn.execute('SELECT jurnal_id,urutan,akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s::uuid[])ORDER BY jurnal_id,urutan',(journals,)).fetchall()if journals else[]
            numbers=conn.execute('SELECT jurnal_id,nomor,mesin FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(%s::uuid[])ORDER BY jurnal_id',(journals,)).fetchall()if journals else[]
            stock={kind:conn.execute('SELECT coalesce(sum(perubahan_jumlah),0),coalesce(sum(perubahan_nilai),0)FROM lajur.peristiwa_stok WHERE gudang_id=%s AND produk_id=%s',(seed[kind],products[who])).fetchone()for kind in('g1','g2')}
            dp=conn.execute('SELECT v.akar_id,v.revisi,v.aksi,v.jumlah_minor,v.snapshot,v.jurnal_id,v.pembalik_id FROM lajur.versi_dp_pemesanan45 v WHERE v.pesanan_id=%s ORDER BY akar_id,revisi',(order,)).fetchall()
            payment_control=conn.execute("SELECT akun,sum(debit-kredit)FROM lajur.baris_jurnal WHERE akun IN('1131','2301')GROUP BY akun ORDER BY akun").fetchall()
            source=conn.execute('SELECT revisi,status,snapshot FROM lajur.versi_pemesanan44 WHERE akar_id=%s ORDER BY revisi',(order,)).fetchall()
            return dict(headers=header,versions=versions,lines=lines,numbers=numbers,stock=stock,dp=dp,payment_control=payment_control,source=source)
    def flow(*args):return _flow(*args,warehouses=warehouses,inspect=inspect)
    flags=dict(LAJUR_ORDER_QA_FIXTURE='PS44_CORE_ONLY',LAJUR_PENGIRIMAN_ENABLED='1',LAJUR_DP_PEMESANAN_ENABLED='1',LAJUR_NOMOR_JURNAL_ENABLED='1')
    with patch.dict(os.environ,flags):
        return commercial_run(base,passwords,companies,products,customers,out,module='pemesanan',flow=flow)


def _flow(page,context,who,company,width,theme,customers,products,passwords,editor,ready,metrics,read_order,pictures,report,*,warehouses,inspect):
    seed=warehouses[who,width];day=date.fromisoformat(seed['day']);display=day.strftime('%d-%m-%Y');due=(day+timedelta(days=30)).strftime('%d-%m-%Y')
    initial_cost=1600000000 if who=='a'else 1680000000
    initial_remainder=1200000000 if who=='a'else 1120000000
    def state(order):return inspect(who,order,width)
    def version(data,ident):return[row for row in data['versions']if row['akar_id']==ident]
    def balance(data,code):return sum(row[3]-row[4]for row in data['lines']if row[2]==code)
    def observed_preview(selector,impact,amount):
        page.wait_for_function('''args=>{const f=document.querySelector(args.selector);return !!f&&/^[0-9a-f]{64}$/.test(f.elements.namedItem('fingerprint')?.value||'')&&f.querySelector(args.impact)?.textContent.includes(args.amount)}''',arg=dict(selector=selector,impact=impact,amount=amount))
    def submit(form,selector):
        action=form.get_attribute('action')
        with page.expect_response(lambda r:r.url==ORIGIN+action and r.request.method=='POST')as response:form.locator(selector).click()
        return response.value.status
    def delivery_editor():
        ready();form=page.locator('form[data-delivery-editor][data-loading="0"]');need(form.count()==1,'Exactly one live shipment editor required');return form
    def fill_delivery(form,item,quantity,reference):
        if form.locator('[name=tanggal]').get_attribute('type')!='hidden':
            form.locator('[name=tanggal]').fill(display);form.locator('[name=item]').select_option(str(item));form.locator('[name=gudang]').select_option(str(seed['g1']))
        form.locator('[name=jatuh_tempo]').fill(due);form.locator('[name=jumlah]').fill(quantity)
        form.locator('[name=akun_belum_tagih]').select_option('1201');form.locator('[name=akun_pendapatan]').select_option('4100');form.locator('[name=referensi]').fill(reference)
        if form.locator('input[type=checkbox][name=serah_terima]').count():form.locator('[name=serah_terima]').check()
    def validate_order(order_url,shipped,remaining,status):
        page.goto(order_url);ready();visible=page.locator('.order-fulfilment-cards'if width==390 else'.order-fulfilment-table')
        need(visible.is_visible(),'Source fulfillment is not visible at this viewport')
        copy=visible.inner_text();need('100 karung'in copy and str(shipped)+' karung'in copy and str(remaining)+' karung'in copy,'Source fulfillment quantities differ')
        need(status in page.locator('#main-content').inner_text(),'Derived order fulfillment status differs')
    def snapshot(label):
        metrics(label);page.screenshot(path=str(pictures/('delivery-'+str(width)+'-'+theme+'-'+label+'.png')),full_page=True)
    def dp_unchanged(data,original):
        need(data['dp']==original['dp']and data['payment_control']==original['payment_control'],'Shipment altered advance history, bank, or customer-advance liability')
    def numbered(data,ident):
        heads=[n for i,n in data['headers']if i==ident];need(len(heads)==1 and re.fullmatch('SJ-[0-9]{4}-[0-9]{6,}',heads[0]),'Automatic shipment number missing')
        ids={j for row in version(data,ident)for j in(row['jurnal_id'],row['pembalik_id'])if j}
        rows=[row for row in data['numbers']if row[0]in ids];need(len(rows)==len(ids)and all(engine=='SJ'and number.startswith('LJ-SJ-')for _,number,engine in rows),'Shipment journal numbers are incomplete or misclassified')
        return heads[0],rows
    # Normal login/company selection, never mocked session/role/CSRF.
    response=page.goto(ORIGIN+BASE);need(response.status==401,'Signed-out shipment route was not denied')
    page.goto(ORIGIN+'/login');page.get_by_label('Email',exact=True).fill('admin-'+who+'@contoh.invalid');page.get_by_label('Kata sandi',exact=True).fill(passwords[3 if who=='a'else 4]);page.get_by_role('button',name='Masuk ke Lajur',exact=True).click();page.wait_for_url(ORIGIN+'/draf')
    cookies={x['name']:x for x in context.cookies()}
    for name in('lajur_session','lajur_csrf'):need(name in cookies and cookies[name]['secure']and cookies[name]['httpOnly']and cookies[name]['sameSite']=='Strict','Authentication cookie attributes lost')
    page.goto(ORIGIN+'/perusahaan');page.get_by_label('Perusahaan',exact=True).select_option(str(company));page.get_by_role('button',name='Masuk ke perusahaan',exact=True).click();page.wait_for_url(ORIGIN+'/draf')
    page.goto(ORIGIN+ORDER);ready();page.get_by_role('link',name='Tambah Pemesanan',exact=True).click();form=editor()
    form.locator('[name=pelanggan]').select_option(str(customers[who]));form.locator('[name=tanggal]').fill(display)
    form.locator('[name="item.0.produk"]').select_option(str(products[who]));form.locator('[name="item.0.satuan"]').select_option('karung');form.locator('[name="item.0.jumlah"]').fill('100');form.locator('[name="item.0.harga"]').fill('400000')
    form.locator('[name=referensi]').fill('Penyerahan '+str(width)+' '+theme)
    order=UUID(form.get_attribute('action').rsplit('/',1)[1]);order_url=ORIGIN+ORDER+'/'+str(order)
    observed_preview('form[data-quote-editor][data-loading="0"]','[data-quote-impact]','Rp 40.000.000,00')
    need(submit(form,'[data-quote-save]')==303,'Order Save did not commit/redirect');page.wait_for_url(order_url);ready()
    initial=state(order);need(initial['stock']['g1']==(2500,2800000000)and initial['stock']['g2']==(100,100000000),'Browser did not receive the specified independent stock fixture')
    item=UUID(initial['source'][0][2]['isian']['item'][0]['id']);need(initial['headers']==[],'Order itself created a shipment')
    # Actual visible DP form supplies a nonzero payment invariant for all
    # shipping operations. No direct journal/payment data is inserted by QA.
    dp_form=page.locator('form[data-dp-editor][data-loading="0"]');need(dp_form.count()==1,'Order inline DP form missing')
    dp_form.locator('[name=tanggal]').fill(display);dp_form.locator('[name=rekening]').select_option('1131');dp_form.locator('[name=akun_uang_muka]').select_option('2301');dp_form.locator('[name=jumlah]').fill('500000');dp_form.locator('[name=referensi]').fill('Pembayaran sebelum penyerahan')
    observed_preview('form[data-dp-editor][data-loading="0"]','[data-dp-impact]','Rp 500.000,00')
    need(submit(dp_form,'[data-dp-save]')==303,'Advance Save did not redirect');ready();paid=state(order);need(len(paid['dp'])==1 and paid['dp'][0][3]==50000000,'Nonzero advance fixture not created through UI')
    page.goto(order_url);ready();before=state(order)
    create=page.get_by_role('link',name='Buat Pengiriman',exact=True);need(create.count()==1,'Order has no contextual shipment action');create.click();form=delivery_editor()
    form.locator('[name=referensi]').fill('Batal sebelum penyerahan');form.locator('[data-delivery-cancel]').click();ready();need(state(order)==before,'Opening/Cancel created a shipment or financial fact')
    page.get_by_role('link',name='Buat Pengiriman',exact=True).click();form=delivery_editor();fill_delivery(form,item,'0','Isian salah tetap')
    key=form.locator('[name=permintaan]').input_value();root_a=UUID(form.get_attribute('action').split('/')[-2]);a_url=ORIGIN+BASE+'/'+str(root_a)
    need(submit(form,'[data-delivery-save]')==422,'Zero shipment not rejected before posting');form=delivery_editor()
    need(form.locator('[name=permintaan]').input_value()==key and form.locator('[name=jumlah]').input_value()=='0'and form.locator('[name=referensi]').input_value()=='Isian salah tetap','Validation lost input or request identity')
    need(form.locator('[name=jumlah]').get_attribute('aria-invalid')=='true','Quantity error is not associated with its field');need(state(order)==before,'Invalid shipment consumed stock, number, journal, or DP')
    fill_delivery(form,item,'60','Penyerahan A');observed_preview('form[data-delivery-editor][data-loading="0"]','[data-delivery-impact]','Rp 24.000.000,00')
    need('1500 kg'in form.locator('[data-delivery-impact]').inner_text(),'Preview omitted 60karung=1500kg source conversion')
    need(page.locator('#delivery-error').is_hidden(),'Corrected quantity still displays old server validation error')
    preview_key=form.locator('[name=fingerprint]').input_value();form.locator('[name=jumlah]').focus();page.keyboard.press('Tab');need(form.evaluate('(f)=>f.contains(document.activeElement)'),'Keyboard focus escaped shipment form')
    need(form.locator('[name=fingerprint]').input_value()==preview_key and'Rp 24.000.000,00'in form.locator('[data-delivery-impact]').inner_text()and'1500 kg'in form.locator('[data-delivery-impact]').inner_text(),'Unchanged blur invalidated valid preview')
    need(form.locator('[name=jumlah]').input_value()=='60'and form.locator('[name=permintaan]').input_value()==key,'Preview/blur lost original input or request key')
    snapshot('form-first60')
    need(submit(form,'[data-delivery-save]')==303,'Shipment A single Save did not redirect');page.wait_for_url(a_url);ready()
    a=state(order);a_original=deepcopy(version(a,root_a));need(len(a_original)==1 and(a_original[0]['jumlah'],a_original[0]['jumlah_dasar'],a_original[0]['nilai'],a_original[0]['hpp'])==(60,1500,2400000000,initial_cost),'Shipment A differs from independent quantity/revenue/HPP oracle')
    need(a['stock']['g1']==(1000,initial_remainder)and a['stock']['g2']==initial['stock']['g2'],'Shipment A changed wrong warehouse or cost')
    need(balance(a,'1201')==2400000000 and balance(a,'4100')==-2400000000 and balance(a,'5100')==initial_cost and balance(a,'1300')==-initial_cost,'Shipment A journals do not reconcile')
    a_number,a_numbers=numbered(a,root_a)
    for _,number,_ in a_numbers:need(number in page.locator('#main-content').inner_text(),'Stored canonical shipment journal number absent from UI')
    need(page.get_by_role('link',name='Buat Tagihan',exact=True).count()==0,'Unimplemented source-invoice action advertised')
    dp_unchanged(a,paid);snapshot('detail-first60')
    validate_order(order_url,60,40,'Dikirim sebagian');need(page.get_by_role('link',name='Ubah Pemesanan',exact=True).count()==0 and page.get_by_role('link',name='Hapus Pemesanan',exact=True).count()==0,'Shipped order still advertises source mutations');snapshot('order-partial60')
    response=page.goto(order_url+'/hapus');need(response.status==200,'Blocked order-delete confirmation did not render');ready();need(page.locator('form[data-quote-delete]').count()==0 and'Pengiriman'in page.locator('#main-content').inner_text(),'Direct order-delete GET hides neither destructive form nor reason');need(state(order)==a,'Blocked order delete GET mutated records')
    # A still leaves40 to ship. Prove pause removes an otherwise available
    # source action, rather than mistaking a full-quota restriction for pause.
    page.goto(order_url);ready();need(page.get_by_role("link",name="Buat Pengiriman",exact=True).count()==1,"Partial source lacks its enabled shipment action")
    with patch.dict(os.environ,{"LAJUR_PENGIRIMAN_ENABLED":"0"}):
        response=page.goto(order_url);need(response.status==200,"Paused partial source is not readable");ready()
        need(page.get_by_role("link",name="Buat Pengiriman",exact=True).count()==0,"Paused partial source still offers shipment creation")
        source_link=page.locator("a[href=\""+BASE+"/"+str(root_a)+"\"]");need(source_link.count()==1 and a_number in source_link.inner_text(),"Paused partial source lost its existing shipment")
        response=page.goto(a_url);need(response.status==200,"Paused partial shipment detail is not readable");ready()
        need("dijeda"in page.locator("#main-content").inner_text()and page.get_by_role("link",name="Ubah Pengiriman",exact=True).count()==0 and page.get_by_role("link",name="Hapus Pengiriman",exact=True).count()==0,"Paused leaf shipment does not clearly suppress mutation actions")
        need(state(order)==a,"Paused partial source/detail reads changed financial state")
    page.goto(order_url);ready();page.get_by_role('link',name='Buat Pengiriman',exact=True).click();form=delivery_editor();fill_delivery(form,item,'41','Sisa hanya40')
    root_b=UUID(form.get_attribute('action').split('/')[-2]);b_url=ORIGIN+BASE+'/'+str(root_b);key_b=form.locator('[name=permintaan]').input_value()
    need(submit(form,'[data-delivery-save]')in(409,422),'Over-fulfillment was not rejected');form=delivery_editor();need(form.locator('[name=permintaan]').input_value()==key_b and form.locator('[name=jumlah]').input_value()=='41','Remaining-quantity failure lost input/key');need(state(order)==a,'Over-fulfillment left a partial financial or stock write')
    need(page.locator('#delivery-error').is_visible(),'Over-fulfillment must expose its server validation banner')
    fill_delivery(form,item,'40','Penyerahan B');observed_preview('form[data-delivery-editor][data-loading="0"]','[data-delivery-impact]','Rp 40.000.000,00')
    need(page.locator('#delivery-error').is_hidden(),'Valid remaining40 preview still displays obsolete over-fulfillment error')
    need(form.locator('[name=jumlah]').input_value()=='40'and form.locator('[name=referensi]').input_value()=='Penyerahan B'and form.locator('[name=permintaan]').input_value()==key_b and UUID(form.get_attribute('action').split('/')[-2])==root_b,'Recovered validation changed input/request identity')
    need(state(order)==a,'Recovery preview mutated shipment/stock/journal/payment state');snapshot('form-final40')
    need(submit(form,'[data-delivery-save]')==303,'Shipment B Save did not redirect');page.wait_for_url(b_url);ready();full=state(order)
    b_original=deepcopy(version(full,root_b));need(len(b_original)==1 and(b_original[0]['jumlah'],b_original[0]['jumlah_dasar'],b_original[0]['nilai'],b_original[0]['hpp'])==(40,1000,1600000000,2800000000-initial_cost),'Final40 residual quantity/revenue/HPP differs')
    need(full['stock']['g1']==(0,0)and balance(full,'5100')==2800000000 and balance(full,'1201')==4000000000 and balance(full,'4100')==-4000000000,'Total100 duplicated or dropped stock/HPP/recognition')
    need(version(full,root_a)==a_original,'Shipment B overwrote A');dp_unchanged(full,paid);b_number,b_numbers=numbered(full,root_b);snapshot('detail-final40')
    validate_order(order_url,100,0,'Selesai dikirim');need(page.get_by_role('link',name='Buat Pengiriman',exact=True).count()==0,'Completed order still offers another shipment')
    # Feature pause must preserve the real source/detail read path. This block
    # sends GETs only: a controlled paused-save503 needs a separate transport
    # receipt contract, so it is deliberately not claimed by this runner.
    with patch.dict(os.environ,{"LAJUR_PENGIRIMAN_ENABLED":"0"}):
        response=page.goto(order_url);need(response.status==200,"Paused shipment source order is no longer readable");ready()
        need(page.get_by_role("link",name="Buat Pengiriman",exact=True).count()==0,"Paused shipment source still advertises a write action")
        for ident,number in((root_a,a_number),(root_b,b_number)):
            link=page.locator("a[href=\""+BASE+"/"+str(ident)+"\"]")
            need(link.count()==1 and number in link.inner_text(),"Pausing shipment hid its existing source history")
        response=page.goto(b_url);need(response.status==200,"Paused shipment detail is no longer readable");ready()
        need(b_number in page.locator("#main-content").inner_text()and"dijeda"in page.locator("#main-content").inner_text(),"Paused detail omitted its source number or pause explanation")
        need(page.get_by_role("link",name="Ubah Pengiriman",exact=True).count()==0 and page.get_by_role("link",name="Hapus Pengiriman",exact=True).count()==0,"Paused shipment detail exposes mutation actions")
        need(page.locator("form[data-delivery-editor],form[data-delivery-delete]").count()==0,"Paused read path exposes a shipment write form")
        need(state(order)==full,"Paused source/detail GETs changed stock, journals, order, or DP");snapshot("paused-readable-detail")
    page.goto(b_url);ready()
    # Real report GETs and contextual source link, with the same authenticated
    # session and narrow root-owned fixture allowlist; never hidden API writes.
    page.goto(ORIGIN+'/penjualan/piutang?'+urlencode(dict(sampai=day.isoformat())));ready()
    source_link=page.get_by_role('link',name=b_number+' · Belum ditagih',exact=True);need(source_link.count()==1 and source_link.get_attribute('href')==BASE+'/'+str(root_b),'AR report uses wrong document kind or source URL');snapshot('ar-source-link')
    source_link.click();page.wait_for_url(b_url);ready();need(state(order)==full,'Reading AR/source detail mutated business facts')
    card=ORIGIN+'/persediaan/kartu-stok?'+urlencode(dict(gudang=str(seed['g1']),barang=str(products[who]),tanggal=display))
    page.goto(card);ready();link=page.locator('a[href="'+BASE+'/'+str(root_b)+'"]');need(link.count()==1 and b_number in link.inner_text(),'Stock card lost source shipment number/link');snapshot('stock-card-zero')
    link.click();page.wait_for_url(b_url);ready();need(state(order)==full,'Reading stock-card/source mutated business facts')
    # B is the physical/cost leaf. A is downstream-blocked, never silently
    # revalued using B's later state. Only B's own correction chain is exercised.
    page.goto(a_url);ready();need(page.get_by_role('link',name='Ubah Pengiriman',exact=True).count()==0,'Nonleaf A still exposes unsafe correction');need('lanjutan'in page.locator('#main-content').inner_text(),'Nonleaf source has no explanation')
    page.goto(b_url);ready();page.get_by_role('link',name='Ubah Pengiriman',exact=True).click();form=delivery_editor();need(all(form.locator('[name='+field+']').get_attribute('type')=='hidden'for field in('tanggal','item','gudang')),'Correction can replace source date/item/warehouse')
    form.locator('[data-delivery-cancel]').click();ready();need(state(order)==full,'Cancelling Edit mutated shipment')
    page.get_by_role('link',name='Ubah Pengiriman',exact=True).click();form=delivery_editor();fill_delivery(form,item,'35','B diperbaiki35');observed_preview('form[data-delivery-editor][data-loading="0"]','[data-delivery-impact]','Rp 38.000.000,00');snapshot('edit35-before-after')
    need(submit(form,'[data-delivery-save]')==303,'First correction did not redirect');page.wait_for_url(b_url);ready();edited=state(order)
    cost35=1050000000 if who=='a'else 980000000
    need(len(version(edited,root_b))==2 and version(edited,root_b)[0]==b_original[0]and version(edited,root_b)[-1]['hpp']==cost35,'First correction overwrote B or used wrong source cost')
    need(edited['stock']['g1']==(125,2800000000-initial_cost-cost35)and balance(edited,'1201')==3800000000,'First correction stock/value/AR differs');dp_unchanged(edited,paid)
    page.get_by_role('link',name='Ubah Pengiriman',exact=True).click();form=delivery_editor();fill_delivery(form,item,'30','B diperbaiki30');observed_preview('form[data-delivery-editor][data-loading="0"]','[data-delivery-impact]','Rp 36.000.000,00')
    need(submit(form,'[data-delivery-save]')==303,'Second correction did not redirect');page.wait_for_url(b_url);ready();second=state(order)
    cost30=900000000 if who=='a'else 840000000
    need(len(version(second,root_b))==3 and second['stock']['g1']==(250,2800000000-initial_cost-cost30)and balance(second,'1201')==3600000000,'Second correction accumulated or dropped stock/revenue')
    need(version(second,root_a)==a_original,'Correcting B changed A');dp_unchanged(second,paid)
    page.get_by_role('link',name='Hapus Pengiriman',exact=True).click();ready();need('retur'in page.locator('#main-content').inner_text(),'Hapus is not distinguished from a real return');page.locator('form[data-delivery-delete]').get_by_role('link',name='Batal',exact=True).click();ready();need(state(order)==second,'Delete confirmation/Cancel mutated stock or journals')
    page.get_by_role('link',name='Hapus Pengiriman',exact=True).click();ready();snapshot('delete-confirmation')
    need(submit(page.locator('form[data-delivery-delete]'),'button[type=submit]')==303,'Hapus shipment did not redirect');page.wait_for_url(b_url);ready();deleted=state(order);chain=version(deleted,root_b)
    need(len(chain)==4 and chain[-1]['aksi']=='hapus'and chain[-1]['jumlah']==chain[-1]['jumlah_dasar']==chain[-1]['nilai']==chain[-1]['hpp']==0 and chain[-1]['jurnal_id']is None and chain[-1]['pembalik_id']is not None,'Hapus did not preserve inverse-only terminal receipt')
    need(deleted['stock']['g1']==(1000,initial_remainder)and balance(deleted,'1201')==2400000000 and balance(deleted,'5100')==initial_cost,'Hapus B did not restore exactly A-only balances')
    need(version(deleted,root_a)==a_original and chain[0]==b_original[0]and deleted['stock']['g2']==initial['stock']['g2'],'Hapus altered original A/B or observer warehouse');dp_unchanged(deleted,paid)
    need(page.get_by_role('link',name='Ubah Pengiriman',exact=True).count()==0 and page.get_by_role('link',name='Hapus Pengiriman',exact=True).count()==0,'Deleted shipment exposes mutation actions');snapshot('deleted-audit')
    validate_order(order_url,60,40,'Dikirim sebagian');need(state(order)==deleted,'Source order readback changed terminal shipment')
    report['checks'].append(dict(case='shipment-actual-ui-order-advance-60-40-invalid-cancel-two-corrections-delete',width=width,theme=theme,method='FIFO'if who=='a'else'AVERAGE',initial_base_kg=2500,first_kg=1500,second_kg=1000,original_a_versions=1,b_versions=4,remaining_shipped_karung=60,remaining_stock_kg=1000,remaining_stock_minor=initial_remainder,unbilled_minor=2400000000,advance_minor=50000000,other_warehouse_and_source_rows_unchanged=True))
    report['checks'].append(dict(case='shipment-real-ar-stock-card-source-navigation-and-order-guards',width=width,theme=theme,ar_source_kind='pengiriman',actual_stock_link=True,source_order_delete_form_absent=True,nonleaf_correction_explained=True,unsupported_source_invoice_absent=True))
    report['checks'].append(dict(case='shipment-feature-paused-real-get-source-history-detail-without-mutation-actions',width=width,theme=theme,source_and_detail_http=200,source_history_retained=True,partial_quota_create_action_suppressed=True,no_post_while_paused=True,financial_state_unchanged=True))
    page.goto(ORIGIN+'/keluar');page.get_by_role('button',name='Keluar',exact=True).click();page.wait_for_url(ORIGIN+'/login');need(not any(x['name']in('lajur_session','lajur_csrf')for x in context.cookies()),'Logout did not clear authenticated cookies')
