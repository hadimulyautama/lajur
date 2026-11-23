"""Synthetic PostgreSQL/Django regression. No deployed target is accepted."""
import hashlib
import json
import os
import secrets
import tempfile
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID, uuid4

if os.geteuid() == 0:
    raise SystemExit('fixture requires nonroot')
if any(k.startswith('PG') or k in ('DATABASE_URL','LAJUR_IDENTITY_DATABASE_URL') for k in os.environ):
    raise SystemExit('external database configuration refused')

from lajur.postgres_store import initialize_runtime, stop_runtime, import_company, connect_company
from lajur.db import initialize, connect, now, uid
from lajur import accounting as ac, banking, product_search, security, trade


def make_ledger(path, company_id, email, password):
    initialize(path)
    with connect(path) as db:
        db.execute("INSERT INTO company VALUES(1,?,'IDR','AVERAGING',NULL,NULL,?)", ('Fixture Company',now()))
        person=security.create_user(db,email,'Fixture Owner',password,'owner')
        roles=[('1100','Bank','asset','bank'),('1200','Receivable','asset','receivable'),
               ('2100','Payable','liability','payable'),('3100','Capital','equity','capital'),
               ('4100','Revenue','revenue','revenue'),('6100','Expense','expense','expense')]
        for code,name,kind,role in roles:
            db.execute('INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)',
                       (uid(),code,name,kind,role,now()))
        db.execute('INSERT INTO contacts VALUES(?,?,?,?,?,?,?)',(uid(),'C-001','Fixture Customer','customer','','',now()))
        db.execute('INSERT INTO products VALUES(?,?,?,?,?,0,?,?)',
                   (uid(),'JS-001','Fixture Service','hour',10000,ac.system_account(db,'revenue'),now()))
        db.execute('CREATE TABLE IF NOT EXISTS tenant_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        db.execute("INSERT INTO tenant_metadata VALUES('company_id',?)",(company_id,))
        return person


def login(client, email, password):
    r=client.get('/login'); assert r.status_code==200
    token=client.cookies['lajur_django_csrf'].value
    r=client.post('/login',{'email':email,'password':password,'csrfmiddlewaretoken':token})
    assert r.status_code==302


def response_body(response):
    """Consume a Django response once and release any streaming resources."""
    try:
        return b''.join(response.streaming_content) if response.streaming else response.content
    finally:
        response.close()


def post_browser_form(client,path,payload):
    return client.post(path,urlencode(payload,doseq=True),content_type='application/x-www-form-urlencoded')


def failure_category(response):
    """Return only a fixed label; never print response body or request data."""
    status=response.status_code
    raw=response_body(response)[:65536].decode('utf-8','replace').lower()
    if status==415 or 'gunakan form aplikasi' in raw:return 'ENCODING'
    if 'csrf' in raw:return 'CSRF'
    if 'saldo kredit' in raw or 'kredit belum tersedia' in raw:return 'OPEN_CREDIT'
    if status==403:return 'ACCESS'
    if status==422:return 'VALIDATION'
    return 'OTHER'


def safe_location(response):
    target=urlsplit(response.get('Location',''))
    if not target.scheme and not target.netloc and not target.fragment and re.fullmatch(r'/trade/[0-9a-fA-F-]{36}',target.path):
        return 'TRADE_UUID'
    return 'OTHER' if response.get('Location') else 'NONE'


class RefundForm(HTMLParser):
    def __init__(self,path):
        super().__init__();self.path=path;self.active=False;self.forms=0;self.fields={};self.banks=set();self.in_banks=False

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form' and a.get('action')==self.path and a.get('method','').lower()=='post':
            self.active=True;self.forms+=1
        elif self.active and tag=='input' and a.get('name') in ('key','csrf','csrfmiddlewaretoken'):
            name=a['name'];self.fields.setdefault(name,[]).append(a.get('value',''))
        elif self.active and tag=='select' and a.get('name')=='bank_account_id':
            self.in_banks=True
        elif self.active and self.in_banks and tag=='option':
            self.banks.add(a.get('value',''))

    def handle_endtag(self,tag):
        if tag=='select':self.in_banks=False
        elif tag=='form':self.active=False


def refund_form(client,path,bank):
    first=client.get(path)
    assert first.status_code in (302,303), 'REFUND_INITIAL_STATUS='+str(first.status_code)
    destination=first['Location'];first.close()
    target=urlsplit(destination);query=parse_qs(target.query,strict_parsing=True)
    assert not target.scheme and not target.netloc and target.path==path and not target.fragment
    assert set(query)=={'intent'} and len(query['intent'])==1
    intent=query['intent'][0];assert re.fullmatch(r'[a-zA-Z0-9_-]{16,100}',intent)
    page=client.get(destination)
    assert page.status_code==200, 'REFUND_FORM_STATUS='+str(page.status_code)
    form=RefundForm(path);form.feed(response_body(page).decode('utf-8'))
    assert form.forms==1 and bank in form.banks
    assert set(form.fields)=={'key','csrf','csrfmiddlewaretoken'}
    assert all(len(values)==1 and values[0] for values in form.fields.values())
    assert form.fields['key'][0]==intent and form.fields['csrf'][0]==form.fields['csrfmiddlewaretoken'][0]
    return {name:values[0] for name,values in form.fields.items()}


def main():
    with tempfile.TemporaryDirectory(prefix='lajur-027-cloud-') as tmp:
        state=Path(tmp); os.environ['LAJUR_DJANGO_STATE_DIR']=str(state)
        os.environ['LAJUR_DJANGO_TESTING']='1'; os.environ['DJANGO_SETTINGS_MODULE']='django_runtime.settings'
        ready=False
        try:
            initialize_runtime(state);ready=True
            import django
            django.setup()
            from django.core.management import call_command
            from django.test import Client
            from django_runtime.models import User,Company,CompanyRole,Membership
            call_command('migrate',interactive=False,verbosity=0)
            password=secrets.token_urlsafe(32); companies=[]; users=[]
            for i in (0,1):
                company_id=str(uuid4()); email='owner'+str(i)+'@example.invalid'
                ledger=state/('fixture-'+str(i)+'.sqlite3')
                actor=make_ledger(ledger,company_id,email,password)
                import_company(ledger,company_id,state)
                company=Company.objects.create(id=UUID(company_id),name='Fixture '+str(i),storage_key=ledger.name,storage_backend='postgresql')
                role=CompanyRole.objects.create(company=company,name='owner',base_role='owner',permissions={'read':['*'],'write':['*']})
                user=User.objects.create_user(id=UUID(actor),email=email,name='Fixture Owner',password=password)
                Membership.objects.create(company=company,role=role,user=user)
                companies.append(company);users.append(user)
            ca,cb=companies;clients=[];product_ids=[]; contexts=[]
            for i,c in enumerate(companies):
                client=Client(enforce_csrf_checks=True);login(client,users[i].email,password);clients.append(client)
                with connect_company(str(c.id),state) as db:
                    actor=db.execute("SELECT * FROM users WHERE role='owner'").fetchone()
                    product_ids.append(ac.create_master(db,actor,'products',{'code':'SYN-SAME','name':'Fixture Search '+str(i),'unit':'hour','price':'1','revenue_account_id':ac.system_account(db,'revenue')},uid()))
                    contexts.append(product_search.company_tag(db))
            for i,client in enumerate(clients):
                r=client.get('/product-lookup/sale',{'q':'SYN-SAME','context':contexts[i]});assert r.status_code==200
                ids={x['id'] for x in json.loads(response_body(r))['items']};assert product_ids[i] in ids and product_ids[1-i] not in ids
                assert client.get('/product-lookup/sale',{'q':'SYN-SAME','context':contexts[1-i]}).status_code==403
            with connect_company(str(ca.id),state) as db:
                actor=db.execute("SELECT * FROM users WHERE role='owner'").fetchone()
                customer=db.execute("SELECT id FROM contacts WHERE kind='customer' LIMIT 1").fetchone()[0]
                product=db.execute("SELECT id FROM products WHERE sku='JS-001'").fetchone()[0]
                bank=banking.create_bank_account(db,actor,{'code':uid(),'name':'Fixture Selected Bank','bank_name':'Fixture'},uid())
                invoice=trade.create_document(db,actor,{'side':'sale','kind':'invoice','date':'2026-10-10','contact_id':customer,'description':'Fixture invoice','lines':[{'product_id':product,'quantity':'1','price':'100'}]},uid())
                trade.create_payment(db,actor,{'side':'sale','contact_id':customer,'date':'2026-10-11','allocations':[{'invoice_id':invoice,'amount':'100'}]},uid())
                line=trade.get_document(db,invoice)['lines'][0]
                trade.create_return(db,actor,{'invoice_id':invoice,'date':'2026-10-12','reason':'Fixture return','lines':[{'line_id':line['id'],'quantity':'1'}]},uid())
            client=clients[0];path='/trade/'+invoice+'/refund'
            form=refund_form(client,path,bank)
            payload={'date':'2026-10-13','amount':'40','reason':'Fixture refund','bank_account_id':bank,**form}
            with connect_company(str(ca.id),state) as db:
                balance=trade.open_amount(db,invoice,'2026-10-13')
                before=db.execute('SELECT COUNT(*) FROM journal_entries').fetchone()[0]
            print('REFUND_CREDIT_AVAILABLE_MINOR='+str(max(0,-balance)),flush=True)
            r=post_browser_form(client,path,payload)
            print('REFUND_POST_STATUS='+str(r.status_code)+' LOCATION='+safe_location(r),flush=True)
            if r.status_code!=303:
                print('REFUND_POST_CATEGORY='+failure_category(r),flush=True)
                raise AssertionError('REFUND_POST_EXPECTED_303')
            location=r['Location'];r.close();refund=location.rsplit('/',1)[-1]
            with connect_company(str(ca.id),state) as db:
                doc=trade.get_document(db,refund);assert doc['metadata']['bank_account']['id']==bank
                count=db.execute('SELECT COUNT(*) FROM journal_entries').fetchone()[0]
            print('REFUND_JOURNAL_DELTA='+str(count-before),flush=True)
            replay=post_browser_form(client,path,payload)
            print('REFUND_REPLAY_STATUS='+str(replay.status_code)+' LOCATION='+safe_location(replay),flush=True)
            if replay.status_code!=303:
                print('REFUND_REPLAY_CATEGORY='+failure_category(replay),flush=True)
                raise AssertionError('REFUND_REPLAY_EXPECTED_303')
            assert replay['Location']==location;replay.close()
            with connect_company(str(ca.id),state) as db:
                after=db.execute('SELECT COUNT(*) FROM journal_entries').fetchone()[0]
                print('REFUND_REPLAY_JOURNAL_DELTA='+str(after-count),flush=True)
                assert after==count
            assert clients[1].get(location).status_code in (403,404,422)
            print('PASS synthetic product lookup and refund tenant separation; PostgreSQL socket only',flush=True)
        finally:
            if ready or (state/'postgres-runtime.json').is_file():
                stop_runtime(state)
            socket=Path('/tmp')/('lajur-pg-'+hashlib.sha256(str(state.resolve()).encode()).hexdigest()[:14])
            if socket.is_dir() and not socket.is_symlink() and socket.stat().st_uid==os.getuid():
                socket.rmdir()

if __name__=='__main__':main()
