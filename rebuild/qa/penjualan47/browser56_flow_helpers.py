"""Page-driven QA helpers only. Root owns fixture, ACL, TLS and browser transport.

No fixture setup, DB connect, grants, identity mocking, SQL writes, application
patches, network fallback or automatic retry occurs here. Importing does no work.
Call only after the release owner hands off the approved synthetic fixture.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

SYNTHETIC_HOSTS=frozenset(('quote-fixture.up.railway.app','sales47-fixture.invalid','localhost','127.0.0.1'))

class StopForReceipt(RuntimeError):
    """An attempted write has no clear outcome; inspect the existing key first."""

class FlowEvidence:
    def __init__(self,page,origin,out,*,handoff,observer):
        parsed=urlsplit(origin)
        if parsed.hostname not in SYNTHETIC_HOSTS or parsed.username or parsed.password or parsed.path not in('','/'):
            raise ValueError('Explicit synthetic origin only')
        if not isinstance(handoff,dict)or handoff.get('scope')!='synthetic-sales56' or handoff.get('fixture_owner')!='root' or handoff.get('acl_approved')is not True:
            raise ValueError('Root fixture/ACL handoff is required before any browser journey')
        if not re.fullmatch('[0-9a-f]{64}',handoff.get('manifest_sha256','')):
            raise ValueError('Exact source manifest required')
        self.page=page;self.origin=origin.rstrip('/');self.out=Path(out)
        self.out.mkdir(parents=False,exist_ok=False)
        self.observer=observer;self.report={'scope':'synthetic actual-page flow','handoff':{k:handoff[k]for k in('scope','fixture_owner','manifest_sha256')},'status':'READY_NOT_RUN','steps':[],'limits':['fixture not Beta','not CI full','root owns setup/cleanup/TLS']}
        self._persist()
    def _persist(self):
        (self.out/'steps.json').write_text(json.dumps(self.report,indent=2,default=str))
    def record(self,label,**detail):
        self.report['steps'].append(dict(label=label,**detail));self._persist()
    def before(self,scope):
        # Observer supplied by root must use actor's read-only SQL transaction.
        return self.observer(scope)
    def ready_form(self,selector):
        form=self.page.locator(selector)
        form.wait_for(state='visible')
        if form.count()!=1:raise AssertionError('Expected exactly one visible live form')
        return form
    def fresh_preview(self,form_selector,save_selector):
        self.page.wait_for_function('''a=>{const f=document.querySelector(a.form);const k=f?.elements.namedItem('fingerprint')?.value||'';const b=f?.querySelector(a.save);return /^[0-9a-f]{64}$/.test(k)&&!!b&&!b.disabled}''',arg={'form':form_selector,'save':save_selector})
        form=self.ready_form(form_selector)
        if not form.locator(save_selector).is_enabled():raise AssertionError('Save is not ready')
        return form.locator('[name=fingerprint]').input_value()
    def cancel(self,label,form,cancel_selector,scope,before):
        href=form.locator(cancel_selector).get_attribute('href')
        if not href or urlsplit(href).netloc:raise AssertionError('Cancel must use the expected local destination')
        form.locator(cancel_selector).click()
        self.page.wait_for_url(self.origin+href)
        after=self.observer(scope)
        if after!=before:raise AssertionError('Opening/preview/cancel changed synthetic business evidence')
        self.record(label,status='PASS',destination=href,business_evidence_unchanged=True)
    def save_once(self,label,form,save_selector):
        action=form.get_attribute('action')
        if not action or not action.startswith('/')or urlsplit(action).netloc:raise AssertionError('Expected local form action')
        key=form.locator('[name=permintaan]').input_value()
        self.record(label,status='POST_PENDING',path=action,request_key=key)
        try:
            with self.page.expect_response(lambda response:response.url==self.origin+action and response.request.method=='POST')as pending:
                form.locator(save_selector).click()
            response=pending.value
        except BaseException as exc:
            self.record(label,status='UNCERTAIN_INSPECT_KEY_NO_RETRY',path=action,request_key=key,error_type=type(exc).__name__)
            raise StopForReceipt('Inspect the recorded request key; do not click Save again')from exc
        self.record(label,status='HTTP_OBSERVED',http_status=response.status,path=action,request_key=key)
        if response.status!=303:raise AssertionError('Save did not return the expected committed303; preserve form/key and inspect')
        return key
    def capture_layout(self,label,width):
        metrics=self.page.evaluate('''()=>({viewport:innerWidth,width:document.documentElement.scrollWidth,h1:[...document.querySelectorAll('h1')].filter(x=>x.getClientRects().length).length,brokenLabels:[...document.querySelectorAll('label[for]')].filter(x=>x.getClientRects().length&&!x.control).map(x=>x.htmlFor)})''')
        if metrics['viewport']!=width or metrics['width']>width+1 or metrics['h1']!=1 or metrics['brokenLabels']:
            raise AssertionError('Layout, heading or label failure: '+str(metrics))
        self.page.screenshot(path=str(self.out/(label+'.png')),full_page=True)
        self.record(label,status='PASS_LAYOUT',metrics=metrics)
    def finish(self):
        self.report['status']='PASS_CASE_ONLY';self._persist()
