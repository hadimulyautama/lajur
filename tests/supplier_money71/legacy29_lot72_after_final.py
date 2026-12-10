from pathlib import Path
import json
from lot72_client import Client
from native_client import ROOT
F=ROOT/'docs/qa/paket-pemasok-lot71';old=json.loads((F/'LOT72-LEGACY29-BEFORE-COMPAT.json').read_text());assert old['status']=='STOP_READBACK_BEFORE_ANY_RETRY'and old['before']==old['after']and 'result'in old
out=F/'LOT72-LEGACY29-AFTER-FINAL.json';assert not out.exists();c=Client();assert c.manifest['module']!=old['module']
sql=old['apply_sql_always_rollback'];assert sql.startswith('BEGIN;')and sql.endswith('ROLLBACK;')and 'COMMIT'not in sql;sql=sql[:-len('ROLLBACK;')]+'SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;'
r=dict(status='INTENT_FORCE_DEFERRED_IN_ROLLBACK_ONLY',module=c.manifest['module'],ids=old['ids'],sql=sql)
out.write_text(json.dumps(r,indent=2))
try:r['result']=c.sql(sql)
except RuntimeError as e:r['rejection']=str(e)
r['after']=c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.baris_jurnal s));");assert r['after']==old['before'];r['status']='CONFIRMED_LEGACY29_REJECTED_AT_FORCED_CONSTRAINT_ROLLED_BACK'if'rejection'in r else'PASS_LEGACY29_FORCED_CONSTRAINT_ROLLED_BACK';out.write_text(json.dumps(r,indent=2));print(json.dumps(dict(status=r['status'],module=c.manifest['module'],rejection=r.get('rejection'),financial_commit=False)));assert 'result'in r and 'rejection'not in r,r.get('rejection')
