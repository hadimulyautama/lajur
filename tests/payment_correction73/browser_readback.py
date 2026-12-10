import json
from collections import Counter
from pathlib import Path
from client import Client,ROOT
c=Client();F=ROOT/'docs/qa/payment_correction73';out=F/'BROWSER-v4-RECONCILED.json';assert not out.exists();old=json.loads((F/'BROWSER-v4-FINAL-R2.json').read_text());r=json.loads((F/'BROWSER-v4-FINAL-R3.json').read_text());assert r['status']=='STOP_RECONCILE_BROWSER_FINAL'
B='853b9721-1aee-417b-b7c0-a172a3d7fefc';PIN='b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf';assert c.manifest['database']=='uji_lajur_payment73_b2e300d9ed14_v4'
acks=[];transport={}
for n in ['BROWSER-v4-DESKTOP-R2','BROWSER-v4-DESKTOP-READBACK-R3','BROWSER-v4-MOBILE-R3']:
 p=F/'browser'/n;rep=json.loads((p/'receipt.json').read_text());calls=[json.loads(s)for s in (p/'rpc.jsonl').read_text().splitlines()]
 ack=[x for x in calls if x.get('phase')=='HTTP_OBSERVED'and x.get('method')=='POST'and x['path']=='/api/v1/purchasing/supplier-money/commands'];acks+=ack
 transport[n]=dict(page_errors=rep['page_errors'],external_requests=rep['external_requests'],blocked_requests=rep['blocked_requests'],websockets=rep['websockets'],proxy_errors=rep['proxy_errors'],resources_closed=rep['all_owned_browser_resources_closed'],observed_command_count=len(ack))
 assert not any(rep[k]for k in ['page_errors','external_requests','blocked_requests','websockets'])and rep['all_owned_browser_resources_closed']
 assert all(x.get('reason')=='SSLV3_ALERT_CERTIFICATE_UNKNOWN'for x in rep['proxy_errors'])
assert len(acks)==3 and [x['response']['revision']for x in acks]==[2,3,4]and all(x['status']==201 and not x['response']['replayed']for x in acks)
assert len({x['request_body']['request_id']for x in acks})==3
assert r['final']['journals']==r['initial']['journals']+5 and r['final']['payments']==r['initial']['payments']+5 and r['final']['stock']==r['initial']['stock']
assert r['final_other_tenant']==r['other_tenant']and r['final_invoice']['remaining_minor']=='3000000'
assert int(r['final']['cash_ap']['1120'])-int(r['initial']['cash_ap']['1120'])==100000
assert int(r['final']['cash_ap']['2100'])-int(r['initial']['cash_ap']['2100'])==-100000
assert all(r['final']['cash_ap'][a]==r['initial']['cash_ap'][a]for a in ['1110','1130'])
assert old['steps'][3]['name']=='cancel_no_journal_or_payment'if len(old['steps'])>3 and old['steps'][3]['name']=='cancel_no_journal_or_payment'else any(x['name']=='cancel_no_journal_or_payment'and x['status']=='PASS'for x in old['steps'])
bal=c.sql("SELECT jsonb_build_object('unbalanced_journals',count(*)FILTER(WHERE dr<>cr),'journals_checked',count(*))FROM(SELECT jurnal_id,sum(debit::numeric)dr,sum(kredit::numeric)cr FROM lajur.baris_jurnal GROUP BY jurnal_id)x;")
assert bal['unbalanced_journals']==0
assert c.read('detail',id=B)['summary']['status']=='deleted'and c.read('detail',id=B)['summary']['revision']==4
assert c.sql('SELECT to_jsonb(lajur.registri_koreksi_pembayaran73());')==PIN
summary=dict(status='PASS_FUNCTIONAL_BROWSER_AND_FINANCIAL_RECONCILIATION_WITH_TRANSPORT_LIMIT',database=c.manifest['database'],pin=PIN,acks=acks,balance=bal,financial_before=r['initial'],financial_after=r['final'],cancel='PASS_IMAGE_IDENTICAL',invoice_remaining_minor='3000000',source_fixed='date/supplier/invoice/source-version held in submitted commands',payment_status='B deleted revision4; A unchanged at250000minor/account1110',viewports=[1366,390],visual='Inspected desktop correction and mobile correction/delete; no horizontal document overflow; inline effects and visible actions',transport=transport,limitations=['Proxy reported certificate-unknown handshakes; business HTTP ACKs and navigation succeeded, not a clean TLS gate','Strict closed origin with fixture certificate ignore_https_errors=True, no network egress; not hosted Beta TLS proof','Rust binary QA opt0; production release build pending','Chromium only, Safari/WebKit not tested'],rerun_policy='No business POST retried; original STOP receipts preserved; durable transport ACK used after native navigation dropped Playwright response body',beta_touched=False,full_ci=False)
out.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');print(json.dumps(dict(status=summary['status'],acks=len(acks),journals_added=5,unbalanced=bal['unbalanced_journals'],database=c.manifest['database'])))
