"""Execute actual Biaya JS delta in Node/minimal DOM; no browser or database."""
import json,shutil,subprocess,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.dokumen_biaya_interaksi import FORM_BEHAVIOR
SCRIPT=FORM_BEHAVIOR.split('<script>',1)[1].split('</script>',1)[0]
PREVIEW=SCRIPT[SCRIPT.index('  async function preview()'):SCRIPT.index("  form.addEventListener('input'")]
REFRESH=SCRIPT[SCRIPT.index('  async function refreshEditor('):SCRIPT.index("  form.addEventListener('submit'")]
HARNESS=r'''
class AbortController{constructor(){const listeners=[];this.signal={aborted:false,addEventListener:(name,fn)=>listeners.push(fn)};this.abort=()=>{this.signal.aborted=true;listeners.forEach(fn=>fn())};}}
const timers=new Map();let timerID=0;
const setTimeout=(fn,ms)=>{timers.set(++timerID,{fn,ms});return timerID;},clearTimeout=id=>timers.delete(id);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const fire=ms=>{for(const[id,t]of [...timers])if(t.ms===ms){timers.delete(id);t.fn();}};
let seq=0,timer=null,controller=null,submitting=false,validBody=null,observedBody=null,actionSeq=0,actionController=null,pendingButtons=null;
const company='company-a',requestTimeout=15000,source='';let raw='company=company-a&request_key=nonce&revisi=1&uraian=KEEP',replaceCount=0,disposed=0;
const body=()=>raw;
const status={textContent:''},save={disabled:false},retry={hidden:true},details={replaceChildren(){}};
const summary={html:'',innerHTML:'',replaceChildren(){},querySelector(){return null;},append(){}};
const mark=message=>{status.textContent=message;save.disabled=true;retry.hidden=true;validBody=null;};
const actionStatus={hidden:true,textContent:''},button={disabled:false},field={name:'uraian',id:'uraian',tagName:'INPUT',value:'KEEP',selectionStart:1,selectionEnd:3,selectionDirection:'forward'};
const parent={parentElement:null,scrollLeft:18,scrollTop:440};
const region={parentElement:parent,attrs:{},querySelector:()=>actionStatus,setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]},contains:e=>e===field,replaceWith(){replaceCount++}};
const controls={company:{value:company},request_key:{value:'nonce'},revisi:{value:'1'}};
const form={action:'https://lajur.test/biaya/dokumen/root',isConnected:true,elements:{namedItem:n=>controls[n]},closest:()=>region,querySelector:()=>null,querySelectorAll:()=>[button],_biayaDispose(){disposed++;actionSeq++;}};
class FormData{constructor(){this.pairs=[...new URLSearchParams(raw)];}[Symbol.iterator](){return this.pairs[Symbol.iterator]();}}
const location={href:form.action,origin:'https://lajur.test'};
const document={activeElement:field,body:{},createElement:()=>({})};
const window={scrollX:11,scrollY:900,scrollTo(x,y){this.scrollX=x;this.scrollY=y;}};
const freshField={...field,focus(options){this.focused=options;parent.scrollTop=999;window.scrollY=999;},setSelectionRange(...values){this.selection=values}};
const next={elements:Object.assign([freshField],{namedItem:n=>controls[n]}),getAttribute:()=>form.action,closest:()=>surface,querySelectorAll:()=>[freshField],querySelector:()=>null};
const surface={querySelectorAll:()=>[],querySelector:()=>null};
class DOMParser{parseFromString(){return{querySelectorAll:()=>[next]};}}
const init=()=>{};
const response=(value={})=>({status:200,ok:true,url:form.action,headers:{get:n=>n==='content-type'?'text/html':null},json:async()=>({company,state:'valid',html:'OK',...value}),text:async()=>'HTML'});
const hangs=options=>new Promise((resolve,reject)=>options.signal.addEventListener('abort',()=>reject(Object.assign(new Error('aborted'),{name:'AbortError'}))));
'''

class BiayaClient69(unittest.TestCase):
    def run_js(self,source):
        node=shutil.which('node')
        if not node:self.skipTest('Node unavailable')
        result=subprocess.run([node],input=source,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)
    def execute(self,code,functions=PREVIEW+REFRESH):
        return self.run_js(HARNESS+'\n(async()=>{'+functions+code+'})().catch(e=>{console.error(e);process.exitCode=1});')

    def test_whole_script_parses(self):
        self.assertTrue(self.run_js('new(require("vm").Script)('+json.dumps(SCRIPT)+');console.log(true);'))

    def test_preview_timeout_shows_retry_preserves_input_and_cleans_timer(self):
        out=self.execute("const fetch=(url,o)=>hangs(o);const pending=preview();fire(15000);await pending;console.log(JSON.stringify({message:status.textContent,retry:retry.hidden,disabled:save.disabled,raw,timers:timers.size}));")
        self.assertIn('terlalu lama',out['message']);self.assertFalse(out['retry']);self.assertTrue(out['disabled']);self.assertIn('uraian=KEEP',out['raw']);self.assertEqual(out['timers'],0)

    def test_preview_obsolete_abort_is_silent(self):
        out=self.execute("const fetch=(url,o)=>hangs(o);const pending=preview();seq++;status.textContent='NEW';controller.abort();await pending;console.log(JSON.stringify({message:status.textContent,timers:timers.size}));")
        self.assertEqual(out,dict(message='NEW',timers=0))

    def test_preview_valid_response_enables_save_and_cleans_timer(self):
        out=self.execute("const fetch=async()=>response();await preview();console.log(JSON.stringify({disabled:save.disabled,valid:validBody,html:summary.innerHTML,timers:timers.size}));")
        self.assertFalse(out['disabled']);self.assertEqual(out['html'],'OK');self.assertIn('uraian=KEEP',out['valid']);self.assertEqual(out['timers'],0)

    def test_refresh_timeout_restores_buttons_and_keeps_original_form(self):
        out=self.execute("const fetch=(url,o)=>hangs(o);const invalidate=()=>{};const pending=refreshEditor('tambah');const busy=button.disabled;fire(15000);await pending;console.log(JSON.stringify({busy,disabled:button.disabled,submitting,message:actionStatus.textContent,raw,replaceCount,timers:timers.size,attrs:region.attrs}));")
        self.assertTrue(out['busy']);self.assertFalse(out['disabled']);self.assertFalse(out['submitting']);self.assertIn('terlalu lama',out['message']);self.assertEqual(out['replaceCount'],0);self.assertIn('KEEP',out['raw']);self.assertEqual(out['attrs'],{});self.assertEqual(out['timers'],0)

    def test_refresh_rejects_changed_input_and_wrong_company(self):
        for case in ('input','company'):
            mutate="raw+='&new=typing';" if case=='input' else "next.elements.namedItem=n=>n==='company'?{value:'company-b'}:controls[n];"
            out=self.execute("const fetch=async()=>{"+mutate+"return response();};const invalidate=()=>{};await refreshEditor('tambah');console.log(JSON.stringify({replaceCount,disabled:button.disabled,message:actionStatus.textContent}));")
            self.assertEqual(out['replaceCount'],0);self.assertFalse(out['disabled']);self.assertTrue(out['message'])

    def test_refresh_success_preserves_context_focus_selection_and_scroll(self):
        out=self.execute("const fetch=async()=>response();const invalidate=()=>{};await refreshEditor('tambah');console.log(JSON.stringify({replaceCount,disposed,focused:freshField.focused,selection:freshField.selection,scroll:[parent.scrollLeft,parent.scrollTop,window.scrollX,window.scrollY],timers:timers.size}));")
        self.assertEqual(out['replaceCount'],1);self.assertEqual(out['disposed'],1);self.assertEqual(out['focused'],dict(preventScroll=True));self.assertEqual(out['selection'],[1,3,'forward']);self.assertEqual(out['scroll'],[18,440,11,900]);self.assertEqual(out['timers'],0)

    def test_enter_inputs_never_save_but_search_still_searches(self):
        handler=SCRIPT[SCRIPT.index("  form.addEventListener('keydown'"):SCRIPT.index('  const readonlyAction=')]
        out=self.run_js("let listener,submits=[],prevented=0;const form={addEventListener:(n,fn)=>listener=fn,requestSubmit:b=>submits.push(b.value),querySelector:()=>({value:'cari'})};"+handler+"for(const name of ['jumlah','tanggal','referensi','q'])listener({key:'Enter',target:{tagName:'INPUT',type:'text',name},preventDefault(){prevented++}});console.log(JSON.stringify({submits,prevented}));")
        self.assertEqual(out,dict(submits=['cari'],prevented=4))

    def test_explicit_tax_switch_clears_then_restores_without_mutating_initial_values(self):
        handler=SCRIPT[SCRIPT.index("   const taxMode=control("):SCRIPT.index("   row.addEventListener('change'")]
        out=self.run_js("const fields={mode_pajak:{value:'tanpa_pajak',addEventListener(n,fn){this.change=fn}},versi_pajak:{value:'tax-version'},kredit_ppn:{value:'masukan'}};const row={},control=(r,n)=>fields[n],taxKey='versi_pajak';"+handler+"const initial=[fields.versi_pajak.value,fields.kredit_ppn.value];fields.mode_pajak.change();const cleared=[fields.versi_pajak.value,fields.kredit_ppn.value];fields.mode_pajak.value='termasuk';fields.mode_pajak.change();console.log(JSON.stringify({initial,cleared,restored:[fields.versi_pajak.value,fields.kredit_ppn.value]}));")
        self.assertEqual(out['initial'],['tax-version','masukan']);self.assertEqual(out['cleared'],['','']);self.assertEqual(out['restored'],out['initial'])

    def test_preview_422_detail_without_company_shows_field_error_as_text_and_never_saves(self):
        out=self.execute("const fetch=async()=>({...response(),ok:false,status:422,json:async()=>({detail:'Item 2: isi tempo <script>bad</script>'})});await preview();console.log(JSON.stringify({message:status.textContent,disabled:save.disabled,validBody,html:summary.innerHTML}));")
        self.assertEqual(out['message'],'Item 2: isi tempo <script>bad</script>')
        self.assertTrue(out['disabled']);self.assertIsNone(out['validBody']);self.assertEqual(out['html'],'')
        self.assertNotIn('Perusahaan tidak sesuai',out['message'])

    def test_preview_nonstring_validation_detail_uses_generic_field_message(self):
        out=self.execute("const fetch=async()=>({...response(),ok:false,status:422,json:async()=>({detail:[{loc:['body'],msg:'invalid'}]})});await preview();console.log(JSON.stringify({message:status.textContent,disabled:save.disabled}));")
        self.assertEqual(out['message'],'Periksa isian. Ringkasan belum tersedia.');self.assertTrue(out['disabled'])

    def test_success_without_company_still_rejected(self):
        out=self.execute("const fetch=async()=>({...response(),json:async()=>({state:'valid',html:'UNTRUSTED'})});await preview();console.log(JSON.stringify({message:status.textContent,disabled:save.disabled,validBody,html:summary.innerHTML}));")
        self.assertIn('Perusahaan tidak sesuai',out['message']);self.assertTrue(out['disabled'])
        self.assertIsNone(out['validBody']);self.assertEqual(out['html'],'')

    def test_obsolete_validation_error_response_is_ignored(self):
        out=self.execute("let resolve;const fetch=()=>new Promise(r=>resolve=r);const pending=preview();seq++;status.textContent='CURRENT';save.disabled=true;resolve({...response(),ok:false,status:422,json:async()=>({detail:'OLD ERROR'})});await pending;console.log(JSON.stringify({message:status.textContent,disabled:save.disabled,timers:timers.size}));")
        self.assertEqual(out,dict(message='CURRENT',disabled=True,timers=0))

if __name__=='__main__':unittest.main()
