"""Actual-page Sales56 journey. Root supplies approved fixture/browser/observer.

No DB/ACL/fixture creation, application patch, direct financial POST, retry, fake
session or principal override. Do not run until root hands off the live fixture.
"""
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path
import re
from uuid import UUID
from browser56_flow_helpers import FlowEvidence

UUID_TEXT=re.compile(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
BASE='/penjualan/barang';ORDER='/penjualan/pemesanan';SHIP='/penjualan/pengiriman'


def run(page,context,model,helpers,read_observer):
    """model protocol is documented in BROWSER56-MODEL.md; secrets stay in memory."""
    origin=model['origin'];width=model['width'];who=model['who'];day=date.fromisoformat(model['day'])
    if width not in(1366,390)or who not in('a','b'):raise ValueError('Explicit fixture role/viewport required')
    accounts=model['accounts'];required={'cash1','cash2','advance','credit','unbilled','receivable','revenue','vat','inventory','cogs'}
    if set(accounts)!=required:raise ValueError('Exact reviewed account map required')
    cost=int(model['sell_hpp_minor']);backcost=int(model['return_hpp_minor'])
    if(cost,backcost)not in((5500000,550000),(6500000,650000)):raise ValueError('Unexpected independent FIFO/average oracle')
    ev=FlowEvidence(page,origin,Path(model['out']),handoff=model['handoff'],observer=read_observer)
    ids={'who':who,'width':width,'company':str(model['company']),'product':str(model['product']),'warehouse':str(model['warehouse'])}
    resume=model.get('resume')
    resume_stage=resume.get('stage','after_shipment')if resume else None
    if resume:
        if resume_stage not in('after_shipment','after_invoice'):raise ValueError('Unknown committed resume stage')
        needed={'order','dp','shipment'}|({'invoice'}if resume_stage=='after_invoice'else set())
        if set(resume['ids'])!=needed or not all(UUID(v) for v in resume['ids'].values()):raise ValueError('Exact committed resume roots required')
        proof=model.get('resume_baseline')or{}
        if proof.get('provenance')!='typed-seed-journals-readonly' or not proof.get('seed_journal_ids') or type(proof.get('state'))is not dict:raise ValueError('Independent typed-seed baseline proof required; no inferred baseline')
        if type(resume.get('known_journal_hashes'))is not dict or not resume['known_journal_hashes'] or not resume.get('parent_evidence'):raise ValueError('Original stopped-case journal evidence required')
        ids.update(resume['ids'])
    journal_hashes=dict(resume.get('known_journal_hashes',{}))if resume else{};ready_hook=helpers.get('ready')if helpers else None
    def need(ok,message):
        if not ok:raise AssertionError(message)
    def ready():
        if ready_hook:ready_hook(page)
        else:page.locator('#loading-state').wait_for(state='hidden')
    def local(path):return origin+path
    def goto(path):
        response=page.goto(local(path));need(response is not None and response.status==200,'GET did not render200 '+path);ready()
    def root(form):
        matches=UUID_TEXT.findall(form.get_attribute('action')or'');need(bool(matches),'Form has no root UUID')
        return str(UUID(matches[-1]))
    def only_choice(form,name):
        locator=form.locator('[name="'+name+'"]');values=locator.locator('option').evaluate_all('(xs)=>xs.map(x=>x.value).filter(Boolean)')
        need(len(values)==1,'Expected one unambiguous source/item choice for '+name);locator.select_option(values[0]);return values[0]
    def field(form,name,value):
        locator=form.locator('[name="'+name+'"]');need(locator.count()==1,'Missing/ambiguous field '+name)
        if locator.get_attribute('type')!='hidden':locator.fill(str(value))
    def choose(form,name,value):form.locator('[name="'+name+'"]').select_option(str(value))
    def click_link(label):
        link=page.locator('#main-content').get_by_role('link',name=label,exact=True);need(link.count()==1,'Expected one visible action '+label)
        link.click();ready()
    def form(selector):return ev.ready_form(selector)
    def preview(selector,button):ev.fresh_preview(selector,button)
    def saved(label,f,button,destination):
        key=ev.save_once(label,f,button);page.wait_for_url(local(destination));ready();return key
    def snapshot():return read_observer(dict(ids))
    def assert_immutable(state):
        current=state['journal_hashes']
        for ident,h in journal_hashes.items():need(current.get(ident)==h,'Original journal changed '+ident)
        journal_hashes.update(current)
    def check(label,parts,quantity,value_minor,position=None):
        state=snapshot();expected={}
        for semantic,amount in parts.items():
            code=accounts[semantic];expected[code]=expected.get(code,0)+amount
        for code in set(accounts.values()):
            delta=Decimal(str(state['ledger'].get(code,0)))-Decimal(str(baseline['ledger'].get(code,0)))
            need(delta==expected.get(code,0),'Ledger delta differs '+label+'/'+code+': '+str(delta)+' vs '+str(expected.get(code,0)))
        need(Decimal(str(state['stock']['quantity']))==Decimal(str(quantity)),'Stock quantity differs '+label)
        need(Decimal(str(state['stock']['value_minor']))==value_minor,'Stock value differs '+label)
        if position is not None:
            need((int(state['position']['sisa_minor']),int(state['position']['kredit_minor']))==position,'AR/credit differs '+label)
        assert_immutable(state)
        ev.record(label,status='PASS_ORACLE',ledger_delta=expected,stock=state['stock'],position=state.get('position'),business_digest=state['business_digest'])
        ev.capture_layout(label+'-'+str(width),width)
        return state
    def cancel(label,selector,cancel_selector,open_form):
        before=snapshot();open_form();f=form(selector)
        ev.cancel(label,f,cancel_selector,dict(ids),before);ready()
    # Authentication is the real page route, never replaced by fixture sessions.
    denied=page.goto(local(BASE));need(denied.status==401,'Signed-out Sales not denied')
    page.goto(local('/login'))
    page.get_by_label('Email',exact=True).fill(model['login']['email'])
    page.get_by_label('Kata sandi',exact=True).fill(model['login']['password'])
    page.get_by_role('button',name='Masuk ke Lajur',exact=True).click();page.wait_for_url(local('/draf'))
    cookies={entry['name']:entry for entry in context.cookies()}
    for name in('lajur_session','lajur_csrf'):
        need(name in cookies and cookies[name]['secure']and cookies[name]['httpOnly']and cookies[name]['sameSite']=='Strict','Authentication cookie attributes differ')
    goto('/perusahaan');page.get_by_label('Perusahaan',exact=True).select_option(str(model['company']))
    page.get_by_role('button',name='Masuk ke perusahaan',exact=True).click();page.wait_for_url(local('/draf'));ready()
    baseline=model['resume_baseline']['state']if resume else snapshot()
    need(Decimal(str(baseline['stock']['quantity']))==10 and int(baseline['stock']['value_minor'])==13000000,'Wrong independently proven10kg/130000 seed baseline')
    if not resume:assert_immutable(baseline)
    else:ev.record('resume-baseline-provenance',status='READONLY_SEED_PROOF',provenance=model['resume_baseline']['provenance'],seed_journal_ids=model['resume_baseline']['seed_journal_ids'],parent_evidence=resume['parent_evidence'],committed_ids=resume['ids'])
    ev.record('real-login-company',status='PASS_AUTH',who=who,width=width)
    quote='form[data-quote-editor][data-loading="0"]';action='form[data-action47-editor][data-ready="1"]';invoice='form[data-invoice-editor]';delivery='form[data-delivery-editor][data-loading="0"]'
    shipment={'cash1':3330000,'advance':-3330000,'vat':-1100000,'unbilled':11100000,'revenue':-10000000,'inventory':-cost,'cogs':cost}
    if not resume:
        # Quote/order create and Cancel through ordinary links.
        goto(ORDER)
        cancel('order-new-cancel',quote,'[data-quote-cancel]',lambda:click_link('Tambah Pemesanan'))
        click_link('Tambah Pemesanan');f=form(quote)
        choose(f,'pelanggan',model['customer']);field(f,'tanggal',day.strftime('%d-%m-%Y'))
        choose(f,'item.0.produk',model['product']);choose(f,'item.0.satuan','kg');field(f,'item.0.jumlah','5');field(f,'item.0.harga','20000')
        choose(f,'item.0.versi_ppn',model['tax_version']);field(f,'referensi','Penjualan '+who+' '+str(width));ids['order']=root(f)
        preview(quote,'[data-quote-save]');saved('order-save',f,'[data-quote-save]',ORDER+'/'+ids['order'])
        check('order-no-accounting',{},10,13000000)
        # Modern DP must be discoverable and the legacy inline form absent.
        need(page.locator('[data-dp-entry-link]').get_attribute('href')==ORDER+'/'+ids['order']+'/dp/baru','DP CTA is not modern source entry')
        need(page.locator('form[data-dp-editor]').count()==0,'Legacy DP form leaked into modern package')
        cancel('DP-new-cancel',action,'[data-action47-cancel]',lambda:click_link('Terima DP'))
        click_link('Terima DP');f=form(action);field(f,'tanggal',day.strftime('%d-%m-%Y'));choose(f,'rekening',accounts['cash1']);choose(f,'akun_uang_muka',accounts['advance'])
        field(f,'jumlah','33300');only_choice(f,'alokasi.0.item');field(f,'alokasi.0.jumlah','33300');ids['dp']=root(f)
        preview(action,'[data-action47-save]');saved('DP-save',f,'[data-action47-save]',BASE+'/uang-muka/'+ids['dp'])
        check('DP-33300',{'cash1':3330000,'advance':-3000000,'vat':-330000},10,13000000)
        goto(ORDER+'/'+ids['order']);need('33.300' in page.locator('.order-dp47').inner_text(),'Modern DP missing from source order summary')
        # Handover5kg; stock/HPP/VAT are posted here exactly once.
        cancel('shipping-new-cancel',delivery,'[data-delivery-cancel]',lambda:click_link('Buat Pengiriman'))
        click_link('Buat Pengiriman');f=form(delivery)
        field(f,'tanggal',day.strftime('%d-%m-%Y'));field(f,'jatuh_tempo',(day+timedelta(days=30)).strftime('%d-%m-%Y'))
        only_choice(f,'item');choose(f,'gudang',model['warehouse']);field(f,'jumlah','5');choose(f,'akun_belum_tagih',accounts['unbilled']);choose(f,'akun_pendapatan',accounts['revenue']);f.locator('[name=serah_terima]').check();ids['shipment']=root(f)
        preview(delivery,'[data-delivery-save]');saved('shipping-save',f,'[data-delivery-save]',SHIP+'/'+ids['shipment'])
        check('shipping-once',shipment,5,13000000-cost)
    elif resume_stage=='after_shipment':
        goto(SHIP+'/'+ids['shipment'])
        check('resume-existing-committed-shipping',shipment,5,13000000-cost)
    billed={'cash1':3330000,'receivable':7770000,'vat':-1100000,'revenue':-10000000,'inventory':-cost,'cogs':cost}
    if resume_stage!='after_invoice':
        # This must be a visible source action, never a hidden/direct fixture URL.
        cancel('linked-invoice-cancel',invoice,'[data-invoice-cancel]',lambda:click_link('Buat Tagihan'))
        goto(SHIP+'/'+ids['shipment']);click_link('Buat Tagihan');f=form(invoice)
        need(f.locator('[name=mode]').input_value()=='dari_pengiriman','Invoice lost linked source mode')
        need(f.locator('[name="item.0.jumlah"]').input_value()=='5','Invoice source remaining quantity differs')
        choose(f,'akun_piutang',accounts['receivable']);field(f,'jatuh_tempo',(day+timedelta(days=30)).strftime('%d-%m-%Y'))
        f.locator('[data-invoice-dp-add]').click();only_choice(f,'dp.0.sumber');only_choice(f,'dp.0.item');field(f,'dp.0.jumlah','33300');ids['invoice']=root(f)
        preview(invoice,'[data-invoice-save]');saved('invoice-inlineDP-save',f,'[data-invoice-save]',BASE+'/'+ids['invoice'])
        check('invoice-inlineDP-no-second-stock',billed,5,13000000-cost,(7770000,0))
    else:
        goto(BASE+'/'+ids['invoice'])
        check('resume-existing-committed-invoice-inlineDP',billed,5,13000000-cost,(7770000,0))
    # Ordinary receipt, bank correction before return dependencies.
    cancel('receipt-new-cancel',action,'[data-action47-cancel]',lambda:click_link('Terima Pembayaran'))
    click_link('Terima Pembayaran');f=form(action);choose(f,'rekening',accounts['cash1']);field(f,'jumlah','77700');only_choice(f,'alokasi.0.item');field(f,'alokasi.0.jumlah','77700');ids['receipt']=root(f)
    preview(action,'[data-action47-save]');saved('receipt-save',f,'[data-action47-save]',BASE+'/penerimaan/'+ids['receipt'])
    paid={'cash1':11100000,'vat':-1100000,'revenue':-10000000,'inventory':-cost,'cogs':cost}
    check('paid-invoice',paid,5,13000000-cost,(0,0))
    click_link('Ubah');f=form(action);choose(f,'rekening',accounts['cash2']);preview(action,'[data-action47-save]');saved('receipt-bank-correction',f,'[data-action47-save]',BASE+'/penerimaan/'+ids['receipt'])
    paid=dict(paid,cash1=3330000,cash2=7770000)
    check('receipt-bank-only-no-financial-replay',paid,5,13000000-cost,(0,0))
    # Paid invoice reference correction must not change its economic event.
    goto(BASE+'/'+ids['invoice'])
    cancel('paid-invoice-edit-cancel',invoice,'[data-invoice-cancel]',lambda:click_link('Ubah'))
    click_link('Ubah');f=form(invoice);field(f,'referensi','Referensi diperbaiki '+who+' '+str(width));field(f,'alasan_koreksi','Perbaiki referensi transaksi contoh tanpa mengubah nilai')
    preview(invoice,'[data-invoice-save]');saved('paid-invoice-reference-correction',f,'[data-invoice-save]',BASE+'/'+ids['invoice'])
    check('paid-invoice-reference-only',paid,5,13000000-cost,(0,0))
    # Paid return creates customer credit; its refund is a separate cash event.
    goto(BASE+'/'+ids['invoice']);cancel('return-new-cancel',action,'[data-action47-cancel]',lambda:click_link('Retur'))
    click_link('Retur');f=form(action);choose(f,'akun_kredit',accounts['credit']);field(f,'alasan','Barang contoh kembali');only_choice(f,'item.0.sumber');field(f,'item.0.jumlah','0.5');choose(f,'item.0.gudang',model['warehouse']);choose(f,'item.0.kondisi','layak_jual')
    field(f,'referensi_pajak','RETUR-'+who+'-'+str(width));f.locator('[name=dokumen_pajak_sah]').check();ids['retur']=root(f)
    preview(action,'[data-action47-save]');saved('paid-return-save',f,'[data-action47-save]',BASE+'/retur/'+ids['retur'])
    returned={'cash1':3330000,'cash2':7770000,'credit':-1110000,'vat':-990000,'revenue':-9000000,'inventory':-cost+backcost,'cogs':cost-backcost}
    check('paid-return-stock-credit',returned,'5.5',13000000-cost+backcost,(0,1110000))
    refund_label='Kembalikan uang dari kredit retur ini'
    cancel('refund-new-cancel',action,'[data-action47-cancel]',lambda:click_link(refund_label))
    click_link(refund_label);f=form(action);choose(f,'rekening',accounts['cash2']);field(f,'jumlah','11100');ids['refund']=root(f)
    preview(action,'[data-action47-save]');saved('refund-save',f,'[data-action47-save]',BASE+'/refund/'+ids['refund'])
    refunded=dict(returned,credit=0,cash2=6660000)
    check('refund-no-second-VAT-stock',refunded,'5.5',13000000-cost+backcost,(0,0))
    click_link('Ubah');f=form(action);choose(f,'rekening',accounts['cash1']);preview(action,'[data-action47-save]');saved('refund-bank-correction',f,'[data-action47-save]',BASE+'/refund/'+ids['refund'])
    corrected=dict(refunded,cash1=2220000,cash2=7770000)
    check('refund-bank-only',corrected,'5.5',13000000-cost+backcost,(0,0))
    # Confirmation+Cancel first; Hapus means wrong refund, not a second return.
    before=snapshot();click_link('Hapus');confirmation=page.locator('form').filter(has=page.get_by_role('button',name='Hapus Transaksi',exact=True));need(confirmation.count()==1,'Expected refund delete confirmation')
    cancel_link=confirmation.get_by_role('link',name='Batal',exact=True);cancel_link.click();page.wait_for_url(local(BASE+'/refund/'+ids['refund']));ready();need(snapshot()['business_digest']==before['business_digest'],'Delete confirmation/Cancel wrote')
    ev.record('refund-delete-confirmation-cancel',status='PASS_NO_WRITE')
    click_link('Hapus');confirmation=page.locator('form').filter(has=page.get_by_role('button',name='Hapus Transaksi',exact=True));need(confirmation.locator('button').count()==1,'Expected one actual refund confirmation button');saved('refund-delete',confirmation,'button',BASE+'/refund/'+ids['refund'])
    check('refund-delete-restores-credit-not-stock',returned,'5.5',13000000-cost+backcost,(0,1110000))
    # Duplicate must only open a new unsaved form; cancel it before any Save.
    goto(BASE+'/'+ids['invoice']);before=snapshot();click_link('Duplikat');f=form(invoice)
    need(f.locator('[name=revisi]').input_value()=='0' and root(f)!=ids['invoice'],'Duplicate inherited root/revision')
    need(f.locator('[data-invoice-dp-row]').count()==0,'Duplicate inherited DP')
    need(f.locator('[name=mode]').input_value()=='langsung','Duplicate retained shipment quota')
    ev.cancel('duplicate-cancel-no-post',f,'[data-invoice-cancel]',dict(ids),before);ready()
    ev.finish();return dict(ids=ids,status='PASS_ACTUAL_PAGE_CASE',evidence=str(ev.out))
