"""One explicitly authorized genuineA apply, always ROLLBACK, never COMMIT.

Reuses the exact browser409 command only after definitive public NOT_FOUND.
No HTTP retry or new preview. Captures original PG error/context and verifies
all public facts/detail/history/status unchanged after the rollback session.
"""
import copy,hashlib,json,os,subprocess
from pathlib import Path
from lot72_client import Client
from native_client import ROOT,DOCKER,literal

F=ROOT/'docs/qa/paket-pemasok-lot71'
REQUEST='09d86ad5-420f-4064-a458-4255ad8476ad'


def main():
    out=F/'LOT72-UPDATE409-PG-ROLLBACK-DIAGNOSIS-v2.json'
    if out.exists():raise RuntimeError('Read existing diagnostic outcome; never replay uncertain writes')
    previous=json.loads((F/'LOT72-UPDATE409-PG-ROLLBACK-DIAGNOSIS.json').read_text())
    if previous['phase']!='BEFORE_READBACK'or'diagnostic_process_exit'in previous:
        raise RuntimeError('Only pre-apply NOT_FOUND spelling assertion may continue')
    rpc=F/'browser/qa-independent-lot72-one-parent-resume-9980/rpc.jsonl'
    rows=[json.loads(line)for line in rpc.read_text().splitlines()if line.strip()]
    record=next(row for row in rows if row.get('path','').endswith('/apply')and row.get('status')==409 and row.get('request_body',{}).get('request_id')==REQUEST)
    body=copy.deepcopy(record['request_body'])
    if set(body)-{'company_id','request_id','event_id','document_id','revision','action','reason','fingerprint','input'}:
        raise RuntimeError('Unexpected browser command keys')
    client=Client()
    assert client.identity['company']==body['company_id']and client.identity['session']=='lajur_pilot_a'
    assert client.manifest['module'][1]=='9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741'
    state=dict(status='INTENT_ONE_EXPLICIT_ROLLBACK_DIAGNOSTIC',database=client.manifest['database'],module=client.manifest['module'],
        original_browser_request=body,original_rpc_sha256=hashlib.sha256(rpc.read_bytes()).hexdigest(),
        http_retry=False,new_preview=False,commit=False,beta_changes=False,phase='BEFORE_READBACK')
    def save():out.write_text(json.dumps(state,indent=2)+'\n')
    def facts():
        return client.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.jurnal x),'line_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x));")
    def absent():
        try:client.read_lot('request',id=REQUEST)
        except RuntimeError as error:
            text=str(error).lower().replace('_',' ')
            if 'no data found'not in text and'query returned no rows'not in text:raise
            return dict(state='NOT_FOUND',evidence=str(error))
        raise RuntimeError('Request already has an outcome; do not execute diagnostic')
    save()
    state['request_before']=absent()
    before=facts();detail=client.read_lot('detail',id=body['document_id']);history=client.read_lot('history',id=body['document_id'])
    assert detail['summary']['revision']==1 and len(history['items'])==1
    state.update(facts_before=before,detail_before=detail,history_before=history,phase='SAVED_BEFORE_SOLE_APPLY_WITH_ROLLBACK');save()
    # psql catches a database error without terminating before ROLLBACK. Even
    # an unexpected successful ACK is deliberately rolled back. This session
    # uses the genuine login/TLS, with no SET ROLE/private function/guard bypass.
    sql="\\set ON_ERROR_STOP on\n\\set VERBOSITY verbose\nBEGIN ISOLATION LEVEL READ COMMITTED READ WRITE;\nSET LOCAL statement_timeout='4000ms';\nSET LOCAL lock_timeout='1000ms';\n\\set ON_ERROR_STOP off\nSELECT lajur.simpan_konversi_lot72("+literal(json.dumps(body))+"::jsonb);\n\\set ON_ERROR_STOP on\nROLLBACK;\n"
    assert '\nCOMMIT;'not in sql
    role='lajur_pilot_a';m=client.manifest
    connection='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
    result=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',connection],input=sql,text=True,capture_output=True,timeout=15,env=dict(os.environ,PGPASSWORD=client._auth['db_passwords'][role]))
    state.update(diagnostic_process_exit=result.returncode,postgres_stdout=result.stdout,postgres_stderr=result.stderr,phase='ROLLBACK_SESSION_EXITED');save()
    after=facts();after_detail=client.read_lot('detail',id=body['document_id']);after_history=client.read_lot('history',id=body['document_id'])
    state.update(facts_after=after,request_after=absent(),detail_after=after_detail,history_after=after_history)
    assert before==after and detail==after_detail and history==after_history
    state.update(status='PASS_PG409_DIAGNOSTIC_ROLLBACK_FACTS_UNCHANGED',phase='READBACK_COMPLETE',
        financial_commit=False,sole_diagnostic_apply_attempt=1,limitations=['No correction has committed; original parent remains revision1.'])
    save();print(json.dumps(dict(status=state['status'],stderr=result.stderr,stdout=result.stdout,facts_unchanged=True,request_state=state['request_after']['state'])),flush=True)


if __name__=='__main__':main()
