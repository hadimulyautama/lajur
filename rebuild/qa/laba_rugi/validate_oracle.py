"""Offline validation of expert supplied LR numbers, NOT an app/report implementation.
No app imports, database, browser, network, fiscal policy or closing exclusion.
"""
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE=Path(__file__).resolve().parent
def main():
    fixture=json.loads((HERE/'oracle.json').read_text())
    assert fixture['status']=='DESIGN_ORACLE_ONLY_NOT_APP_RUNTIME'
    journals=fixture['canonical_journals']
    extensions=fixture['scenario_extensions']
    for j in journals+sum(extensions.values(),[]):
        date.fromisoformat(j['tanggal'])
        accounts=fixture['companies'][j['perusahaan']]['accounts']
        for line in j['baris']:
            assert line['akun'] in accounts
            assert type(line['debit']) is int and type(line['kredit']) is int
            assert line['debit']>=0 and line['kredit']>=0 and bool(line['debit'])!=bool(line['kredit'])
        assert sum(l['debit'] for l in j['baris'])==sum(l['kredit'] for l in j['baris'])
    def projection(company,start,end,extra=()):
        accounts=fixture['companies'][company]['accounts']
        opening=defaultdict(int);debit=defaultdict(int);credit=defaultdict(int)
        for j in journals+list(extra):
            if j['perusahaan']!=company:continue
            if j['tanggal']<start:
                for line in j['baris']:opening[line['akun']]+=line['debit']-line['kredit']
            if start<=j['tanggal']<=end:
                for line in j['baris']:
                    debit[line['akun']]+=line['debit'];credit[line['akun']]+=line['kredit']
        ns={key:[opening[key],debit[key],credit[key],opening[key]+debit[key]-credit[key]] for key in accounts}
        contributions={key:(credit[key]-debit[key] if value['kategori']=='pendapatan' else debit[key]-credit[key]) for key,value in accounts.items() if value['kategori'] in ('pendapatan','beban')}
        income=sum(contributions[key] for key,a in accounts.items() if a['kategori']=='pendapatan')
        expense=sum(contributions[key] for key,a in accounts.items() if a['kategori']=='beban')
        assert income-expense == -sum(row[1]-row[2] for key,row in ns.items() if accounts[key]['kategori'] in ('pendapatan','beban'))
        assert sum(debit.values())==sum(credit.values())
        return {'pendapatan':income,'beban':expense,'laba':income-expense,'ledger_debit':sum(debit.values()),'ledger_kredit':sum(credit.values())},ns,contributions
    results=[]
    snapshots={}
    for case in fixture['expected']:
        extra=extensions.get(case['scenario'],[])
        actual,ns,contributions=projection(case['perusahaan'],case['awal'],case['akhir'],extra)
        for key in ('pendapatan','beban','laba','ledger_debit','ledger_kredit'):
            if key in case:assert actual[key]==case[key],(case['key'],key,actual[key],case[key])
        for key,wanted in fixture['expected_accounts'].get(case['key'],{}).items():
            assert contributions[key]==wanted,(case['key'],key)
        snapshots[case['key']]=(actual,ns,contributions)
        results.append({'case':case['key'],'status':'PASS','values':actual})
    may=snapshots['A_may']
    meta=fixture['companies']['QA-LR-A']['accounts']
    wrong_ending_profit=-sum(row[3] for key,row in may[1].items() if meta[key]['kategori'] in ('pendapatan','beban'))
    assert wrong_ending_profit==62003 and wrong_ending_profit!=may[0]['laba']==7002
    april=snapshots['A_apr'];assert april[2]['NET0']==0 and april[1]['NET0'][1:3]==[700,700]
    assert meta['KP']['saldo_normal']=='debit' and april[2]['KP']==-12000
    assert meta['KB']['saldo_normal']=='kredit' and april[2]['KB']==-4000
    assert not meta['OPER']['aktif'] and april[2]['OPER']==25000
    assert april[2]['P_REV']==april[2]['P_EXP']==0
    assert snapshots['A_with_closing_apr'][0]['laba']==0
    assert snapshots['A_with_closing_apr_may'][0]['laba']==7002
    closing_equity_credit=sum(line['kredit']-line['debit'] for j in extensions['canonical_with_closing'] for line in j['baris'] if line['akun']=='EQ')
    assert closing_equity_credit==55001
    # Nonposting documents are deliberately a separate collection, not canonical rows.
    assert len(fixture['nonposting_documents'])==1 and len([j for j in journals if j['perusahaan']=='QA-LR-A'])==20
    print(json.dumps({'status':'OFFLINE_ORACLE_PASS','numeric_cases':results,'counterexamples':{'ending_NS_is_not_period_profit':{'incorrect_ending':wrong_ending_profit,'correct_May':7002},'canonical_with_closing_is_not_preclosing_profit':{'canonical_April':0,'before_closing_April':55001},'closing_equity_credit':closing_equity_credit},'application_runtime':'NOT_IMPLEMENTED_NOT_TESTED','scope':'offline arithmetic only; no production filter/policy or source changes'}))
if __name__=='__main__':main()
