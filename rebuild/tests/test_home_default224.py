"""Only changed entry-default branches; real responses, synthetic identity/DB doubles."""
import ast,hashlib,json,secrets,sys,types,unittest
from pathlib import Path
from uuid import UUID
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from contextlib import contextmanager
from unittest.mock import Mock
from fastapi import HTTPException,Request,Form
from fastapi.responses import RedirectResponse,HTMLResponse

SOURCE=Path(__file__).resolve().parents[1]/'app/web.py'
ACTOR=UUID('11111111-1111-4111-8111-111111111111')
COMPANY=UUID('22222222-2222-4222-8222-222222222222')
OTHER=UUID('33333333-3333-4333-8333-333333333333')

class Connection:
    def __init__(self,companies=(COMPANY,),membership=True):
        self.companies=companies;self.membership=membership;self.calls=[];self.answer=None;self.sessions=[]
    def execute(self,sql,params=()):
        self.calls.append((sql,params))
        if 'SELECT count(*) FROM lajur.percobaan_login'in sql:self.answer=(0,)
        elif 'SELECT jumlah FROM lajur.percobaan_login'in sql:self.answer=None
        elif 'RETURNING jumlah'in sql:self.answer=(1,)
        elif 'SELECT u.id,u.sandi_hash'in sql:self.answer=(ACTOR,'synthetic-password-hash')
        elif 'SELECT c.id FROM lajur.perusahaan'in sql:self.answer=[(x,)for x in self.companies]
        elif 'SELECT'==sql[:6]and'sesi'in sql:self.answer=None
        elif sql.startswith('UPDATE lajur.sesi'):self.answer=('synthetic-session-hash',)if self.membership else None
        elif sql.startswith('INSERT INTO lajur.sesi'):self.sessions.append(params);self.answer=None
        else:self.answer=None
        return self
    def fetchone(self):return self.answer
    def fetchall(self):return self.answer

class HomeDefault224(unittest.TestCase):
    def setUp(self):
        self.conn=Connection();self.session=(ACTOR,COMPANY);self.membership=True;self.password_ok=True;self.login_csrf=Mock();self.csrf=Mock()
        @contextmanager
        def identity():yield self.conn
        @contextmanager
        def reader():
            yield SimpleNamespace(execute=lambda *a:SimpleNamespace(fetchone=lambda:(True,)if self.membership else None))
        pkg=types.ModuleType('home224_fixture');pkg.__path__=[]
        recovery=types.ModuleType('home224_fixture.pemulihan_web');recovery.wants_html=lambda req:False
        sys.modules[pkg.__name__]=pkg;sys.modules[recovery.__name__]=recovery
        self.addCleanup(sys.modules.pop,pkg.__name__,None);self.addCleanup(sys.modules.pop,recovery.__name__,None)
        self.ns=dict(__package__=pkg.__name__,Request=Request,UUID=UUID,Form=Form,HTTPException=HTTPException,RedirectResponse=RedirectResponse,
          _session=lambda request:self.session,_login_page=lambda *a,**k:HTMLResponse('<form data-synthetic-login></form>',status_code=k.get('status',200)),
          identity_stream116=SimpleNamespace(reader=reader,PRINCIPAL='synthetic principal query'),db=SimpleNamespace(identitas=identity),
          _login_csrf=self.login_csrf,_csrf=self.csrf,hashlib=hashlib,sandi=SimpleNamespace(cocok=lambda *a:self.password_ok),
          secrets=secrets,_DUMMY='synthetic-dummy',_hash=lambda value:hashlib.sha256(value.encode()).hexdigest(),
          datetime=datetime,timezone=timezone,timedelta=timedelta,SESSION_SECONDS=30*24*60*60)
        tree=ast.parse(SOURCE.read_text());nodes=[]
        for n in tree.body:
            if isinstance(n,ast.FunctionDef)and n.name in('login_form','login','select_company'):
                n.decorator_list=[];nodes.append(n)
        self.assertEqual(len(nodes),3)
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(SOURCE),'exec'),self.ns)
        self.request=SimpleNamespace(cookies={'lajur_session':'synthetic-token'})
    def enter(self):return self.ns['login_form'](self.request)
    def login(self):return self.ns['login'](self.request,'qa@example.invalid','synthetic-password','synthetic-csrf')
    def test_existing_valid_company_enters_home(self):
        r=self.enter();self.assertEqual((r.status_code,r.headers['location']),(303,'/beranda'));self.assertEqual(r.headers['cache-control'],'no-store')
    def test_no_company_still_requires_selection(self):
        self.session=(ACTOR,None);self.assertEqual(self.enter().headers['location'],'/perusahaan')
    def test_inactive_membership_still_requires_selection(self):
        self.membership=False;self.assertEqual(self.enter().headers['location'],'/perusahaan')
    def test_expired_session_still_shows_login(self):
        def expired(request):raise HTTPException(401,'expired fixture')
        self.ns['_session']=expired;self.assertIn(b'data-synthetic-login',self.enter().body)
    def test_forbidden_session_is_not_swallowed(self):
        def forbidden(request):raise HTTPException(403,'forbidden fixture')
        self.ns['_session']=forbidden
        with self.assertRaises(HTTPException)as e:self.enter()
        self.assertEqual(e.exception.status_code,403)
    def test_new_login_with_single_company_enters_home_and_keeps_cookie_flags(self):
        r=self.login();self.assertEqual(r.headers['location'],'/beranda');self.assertEqual(len(self.conn.sessions),1)
        cookies=r.headers.getlist('set-cookie')
        for name in('lajur_session=','lajur_csrf='):
            c=next(x for x in cookies if x.startswith(name));self.assertIn('Secure',c);self.assertIn('HttpOnly',c);self.assertIn('SameSite=strict',c);self.assertIn('Max-Age=2592000',c)
        self.login_csrf.assert_called_once()
    def test_multiple_companies_are_not_automatically_selected(self):
        self.conn.companies=(COMPANY,OTHER);r=self.login();self.assertEqual(r.headers['location'],'/perusahaan');self.assertIsNone(self.conn.sessions[0][2])
    def test_login_csrf_rejection_occurs_before_db(self):
        self.login_csrf.side_effect=HTTPException(403,'csrf fixture')
        with self.assertRaises(HTTPException):self.login()
        self.assertEqual(self.conn.calls,[])
    def test_wrong_password_creates_no_session(self):
        self.password_ok=False
        with self.assertRaises(HTTPException)as e:self.login()
        self.assertEqual(e.exception.status_code,401);self.assertEqual(self.conn.sessions,[])
    def test_company_selection_enters_home_after_existing_checks(self):
        r=self.ns['select_company'](self.request,COMPANY,'synthetic-csrf');self.assertEqual(r.headers['location'],'/beranda');self.csrf.assert_called_once()
        sql,params=self.conn.calls[-1];self.assertIn("m.peran='admin'",sql);self.assertEqual(params[0],COMPANY);self.assertEqual(params[-1],COMPANY)
    def test_unavailable_company_still_denied(self):
        self.conn.membership=False
        with self.assertRaises(HTTPException)as e:self.ns['select_company'](self.request,OTHER,'synthetic-csrf')
        self.assertEqual(e.exception.status_code,403)
    def test_company_csrf_rejection_occurs_before_db(self):
        self.csrf.side_effect=HTTPException(403,'csrf fixture')
        with self.assertRaises(HTTPException):self.ns['select_company'](self.request,COMPANY,'wrong')
        self.assertEqual(self.conn.calls,[])

if __name__=='__main__':unittest.main()
