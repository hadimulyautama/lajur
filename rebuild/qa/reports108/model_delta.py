"""New financial reader/model risks only; no cosmetic tests or old suite rerun."""
from pathlib import Path
from datetime import date,datetime,timezone
from uuid import uuid4
import copy,hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app import arus_kas as cash,neraca
from app.arus_kas_tampilan import render
out=Path(__file__).resolve().parents[5]/'output/lajur-reports108-tim3';out.mkdir(exist_ok=True)
checks=[]
def check(name,ok):
    if not ok:raise AssertionError(name)
    checks.append(name)
def reject(name,fn,types=(ValueError,PermissionError)):
    try:fn()
    except types:checks.append(name)
    else:raise AssertionError(name)
company=uuid4();period=cash.Period(date(2026,1,2),date(2026,1,31));factor=100000
payload=dict(company=str(company),start='2026-01-02',cutoff='2026-01-31',cash_codes=[['1100',None,'aset',True,'debit'],['1101','1100','aset',True,'debit'],['9901','1100','aset',False,'debit']],opening=1000*factor,closing=930*factor,invalid_journals=0,ledger_fingerprint=hashlib.sha256(b'synthetic-visual-ledger').hexdigest(),cash_codes_fingerprint=hashlib.sha256(b'synthetic-visual-cash-codes').hexdigest(),rows=[[str(uuid4()),'2026-01-02',0,120*factor,False,2,120*factor,120*factor],[str(uuid4()),'2026-01-23',50*factor,0,False,2,50*factor,50*factor],[str(uuid4()),'2026-01-24',100*factor,100*factor,True,2,100*factor,100*factor]])
r=cash.compose(payload,company,period);check('Model reconciles seed without inferring classification',(r.opening,r.net,r.closing,r.difference)==(1000*factor,-70*factor,930*factor,0)and not r.classification_complete)
reject('Tenant mismatch rejected',lambda:cash.compose(payload,uuid4(),period))
wrong=copy.deepcopy(payload);wrong['rows'].append(wrong['rows'][0]);reject('Duplicate journal rejected',lambda:cash.compose(wrong,company,period))
wrong=copy.deepcopy(payload);wrong['closing']+=1;reject('Unreconciled balance rejected',lambda:cash.compose(wrong,company,period))
wrong=copy.deepcopy(payload);wrong['rows'][0][4]=True;reject('Unproven pure transfer rejected',lambda:cash.compose(wrong,company,period))
wrong=copy.deepcopy(payload);wrong['cash_codes']=[];reject('Missing canonical cash root rejected',lambda:cash.compose(wrong,company,period))
wrong=copy.deepcopy(payload);wrong['invalid_journals']=1;reject('Unbalanced ledger rejected',lambda:cash.compose(wrong,company,period))
check('Neraca future cutoff clamped to current WIB day',neraca.effective_cutoff(date(2027,1,31),datetime(2026,12,31,16,59,tzinfo=timezone.utc)).day==date(2026,12,31))
check('WIB midnight cutoff progresses to next book day',neraca.effective_cutoff(date(2027,1,31),datetime(2026,12,31,17,tzinfo=timezone.utc)).day==date(2027,1,1))
check('Cash effective range uses same WIB clamp',cash.effective_period(date(2026,12,1),date(2027,1,31),datetime(2026,12,31,16,59,tzinfo=timezone.utc)).cutoff==date(2026,12,31))
reject('Naive timestamp rejected',lambda:cash.effective_period(date(2026,1,1),date(2026,12,31),datetime(2026,12,13)))
reject('Future-only cash period rejected',lambda:cash.effective_period(date(2027,1,1),date(2027,1,31),datetime(2026,12,13,tzinfo=timezone.utc)))
(out/'arus-kas-synthetic-preview.html').write_text(render(r))
(out/'MODEL-DELTA.json').write_text(json.dumps(dict(status='PASS',checks=checks,scope='New financial model/cutoff delta only; synthetic payload; not DB/runtime/permissions proof',preview='synthetic visual model; fingerprints are explicitly synthetic, not actual native ledger'),indent=2)+'\n')
print(json.dumps(dict(status='PASS',checks=len(checks))))
