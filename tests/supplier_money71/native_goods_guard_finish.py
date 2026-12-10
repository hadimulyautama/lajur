"""Complete only the unproved negative/read cases; never replay successful writes."""
import copy,json
from native_client import Client,ROOT,literal
c=Client();folder=ROOT/'docs/qa/paket-pemasok-lot71';out=folder/'NATIVE-GOODS-GUARD-FINISH.json'
if out.exists():raise RuntimeError('Read existing receipt before repeating')
s=json.loads((folder/'NATIVE-GOODS-REFUND-460e6f5e06f5.json').read_text());delta=json.loads((folder/'NATIVE-GOODS-GUARD-DELTA.json').read_text());assert delta['status']=='PASS_EXACT_SOURCE_GUARD_DELTA_NO_FINANCIAL_WRITE'and c.manifest['database']==s['database']==delta['database'];assert s['current']=='source_dp_update_blocked'and 'create_refund'in s['completed']
advance=s['results']['create_dp70']['body'];refund=s['results']['create_refund']['body'];before=c.sql('SELECT to_jsonb(count(*))FROM lajur.jurnal;');assert before==72
result={'status':'STARTED_READ_AND_REJECTION_ONLY','database':c.manifest['database'],'base_module':c.manifest['module'],'schema_delta':delta['delta_sha256'],'checks':[],'new_financial_writes':False}
def save():out.write_text(json.dumps(result,indent=2)+'\n')
save()
for action in ['update','delete']:
 change=copy.deepcopy(advance);import uuid;change.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),revision=1,action=action,reason='Koreksi DP pengujian',fingerprint=None)
 if action=='update':change['input']['amount_minor']='15000000'
 else:change['input']=None
 try:c.sql('SELECT lajur.pratinjau_uang_muka_pembelian70('+literal(json.dumps(change))+'::jsonb);');raise AssertionError('Unexpected success')
 except RuntimeError as e:assert 'DP mempunyai refund aktif; koreksi atau hapus refund terlebih dahulu'in str(e),str(e)
 result['checks'].append('source_dp_'+action+'_blocked_explicitly');save()
detail=c.read('detail',id=refund['document_id']);assert detail['sources'][0]['number']and detail['sources'][0]['amount_minor']=='8000000'and detail['cash_account']=={'value':'1120','label':'Kas Kecil'};result['checks'].append('source_numbers_and_account_label')
rows=c.read('documents',q=detail['summary']['supplier']['label']);assert rows['pagination']['total']==1 and[x['document_id']for x in rows['items']]==[refund['document_id']];result['checks'].append('supplier_search_count_and_page')
remaining=c.read('advances');match=next(x for x in remaining['items']if x['source']==refund['input']['source']);assert match['remaining_minor']=='12000000'and match['refunded_minor']=='8000000';result['checks'].append('remaining_dp_not_double_subtracted')
assert c.sql('SELECT to_jsonb(count(*))FROM lajur.jurnal;')==before
result.update(status='PASS_NATIVE_GOODS_REFUND_GUARD_DELTA',financial_history_preserved=True,journals=before,scope='Targeted delta, not sealed final module or HTTP/browser');save();print(json.dumps(result))
