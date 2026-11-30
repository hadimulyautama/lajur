"""Exact scenario oracles and financial-form isolation; browser QA is separate."""
import json,subprocess,sys,unittest
from html.parser import HTMLParser
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import simulasi_keuntungan as sim,konversi_tampilan as view
from test_konversi_produk import seed

def scenario(**changes):
    data=dict(total='100000000',outputs=[dict(quantity='100'),dict(quantity='20')],prices=['12000','5000'])
    data.update(changes);return data

def calc(data):
    source=sim.CALCULATOR+'\nconsole.log(JSON.stringify(calculate('+json.dumps(data)+'),(k,v)=>typeof v==="bigint"?v.toString():v));'
    run=subprocess.run(['node','-e',source],check=True,capture_output=True,text=True)
    return json.loads(run.stdout)

class FormParser(HTMLParser):
    def __init__(self):super().__init__();self.inside=False;self.forms=[];self.current=[];self.panel_inside=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.inside=True;self.current=[]
        if self.inside and tag in ('input','select','textarea') and 'name' in a:self.current.append(a['name'])
        if 'data-profit-simulator' in a:self.panel_inside.append(self.inside)
    def handle_endtag(self,tag):
        if tag=='form':self.forms.append(self.current);self.inside=False

class ProfitChecks(unittest.TestCase):
    def test_finance_oracle_and_selling(self):
        x=calc(scenario(sellingEnabled=True,selling='40000'))
        self.assertEqual((x['revenue'],x['profit'],x['margin'],x['contribution'],x['breakeven']),('130000000','30000000','2308','26000000','940000'))
        self.assertEqual(calc(scenario())['breakeven'],'900000')
    def test_unknown_different_from_explicit_zero(self):
        a=calc(scenario(prices=['12000','']));self.assertIsNone(a['profit']);self.assertEqual(a['known'],'120000000')
        b=calc(scenario(prices=['12000','0']));self.assertEqual(b['profit'],'20000000')
    def test_zero_income_loss_not_hidden(self):
        x=calc(scenario(prices=['0','0']));self.assertEqual(x['profit'],'-100000000');self.assertIsNone(x['margin'])
        self.assertEqual(calc(scenario(prices=['1','1']))['profit'],'-99988000')
    def test_missing_cost_not_zero(self):
        self.assertIsNone(calc(scenario(total=None))['profit']);self.assertEqual(calc(scenario(total='0'))['profit'],'130000000')
    def test_optional_zero_output_needs_no_price(self):
        x=calc(scenario(outputs=[dict(quantity='100'),dict(quantity='0')],prices=['12000','']))
        self.assertEqual((x['revenue'],x['profit']),('120000000','20000000'))
    def test_zero_main_no_division(self):
        self.assertIsNone(calc(scenario(outputs=[dict(quantity='0'),dict(quantity='20')],prices=['','5000']))['breakeven'])
    def test_round_each_output_once_half_cent(self):
        x=calc(scenario(total='0',outputs=[dict(quantity='0.5'),dict(quantity='0.5')],prices=['0.01','0.01']))
        self.assertEqual(x['revenue'],'2')
        x=calc(scenario(total='0',outputs=[dict(quantity='0.000001')],prices=['5000']))
        self.assertEqual(x['revenue'],'1')
    def test_decimal_comma_and_no_thousands_separator(self):
        x=calc(scenario(total='0',outputs=[dict(quantity='2.5')],prices=['1,25']))
        self.assertEqual(x['revenue'],'313')
        for bad in ('1.000,00','-1','1e3','Infinity','abc','1.001'):
            self.assertIsNone(calc(scenario(prices=['12000',bad]))['revenue'])
    def test_missing_selling_only_holds_contribution(self):
        x=calc(scenario(sellingEnabled=True));self.assertEqual(x['profit'],'30000000');self.assertIsNone(x['contribution']);self.assertIsNone(x['breakeven'])
    def test_big_values_exact_strings_unsafe_json_number_unknown(self):
        x=calc(scenario(total='9007199254740993',outputs=[dict(quantity='1')],prices=['0']))
        self.assertEqual(x['profit'],'-9007199254740993')
        self.assertIsNone(calc(scenario(total=9007199254740993))['profit'])
    def test_value_allocation_does_not_double_count_side_revenue(self):
        data=scenario();data['allocation']='8000000';x=calc(data);data['allocation']='10000000';y=calc(data)
        self.assertEqual(x['profit'],'30000000');self.assertEqual(x['profit'],y['profit'])
    def test_markup_financial_form_isolation(self):
        values=seed();html=view.editor(uuid4(),values)
        p=FormParser();p.feed(html);self.assertEqual(p.panel_inside,[False]);self.assertEqual(len(p.forms),1)
        self.assertFalse(any('profit' in name for name in p.forms[0]))
        self.assertIn('</form>'+view.SCRIPT,html)
        self.assertIn('type="button" data-profit-reset',sim.panel().replace('class="secondary" ',''))
        self.assertNotIn(' name=',sim.panel())
    def test_uncertain_recovery_has_no_simulator(self):
        html=view.editor(uuid4(),seed(),uncertain=True)
        self.assertNotIn('data-profit-simulator',html);self.assertIn('data-retry',html)
    def test_breakeven_independent_from_main_sale_price(self):
        x=calc(scenario(prices=['','5000']));self.assertIsNone(x['profit']);self.assertEqual(x['breakeven'],'900000')
    def test_breakeven_negative_and_rounded_is_labeled_estimate(self):
        self.assertEqual(calc(scenario(prices=['','60000']))['breakeven'],'-200000')
        self.assertIn('Sekitar ',sim.CLIENT);self.assertIn('bukan batas minimum',sim.CLIENT)
    def test_both_client_scripts_parse(self):
        for source in ('(()=>{'+sim.CALCULATOR+sim.CLIENT+'})();',view.SCRIPT[8:-9]):
            subprocess.run(['node','--check'],input=source,text=True,check=True,capture_output=True)
    def test_scaffold_and_ready_panel_have_distinct_dom_ids(self):
        class Labels(HTMLParser):
            def __init__(self):super().__init__();self.ids=[];self.labels=[];self.descriptions=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if 'id' in a:self.ids.append(a['id'])
                if tag=='label' and 'for' in a:self.labels.append(a['for'])
                if 'aria-describedby' in a:self.descriptions.extend(a['aria-describedby'].split())
        p=Labels();p.feed(sim.panel()+sim.panel())
        self.assertEqual(len(p.ids),len(set(p.ids)))
        self.assertTrue(all(p.ids.count(x)==1 for x in p.labels+p.descriptions))
        self.assertIn("panel.id+'-price-'",sim.CLIENT)
    def test_seed_escapes_untrusted_product_text(self):
        html=sim.panel({'hasil':{'nama':'</script><img src=x onerror=alert(1)>'}},'a'*64)
        self.assertNotIn('</script><img',html)

if __name__=='__main__':unittest.main()
