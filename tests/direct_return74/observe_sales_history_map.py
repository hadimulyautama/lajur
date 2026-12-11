"""Read-only catalogue observation after the reviewed source delta; no seal."""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-HISTORY-LOT-MAP-DRAFT.json';assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-unbilled1.json').read_text());assert m['status']=='ACTIVE_UNBILLED74_HISTORY_PIN_HOLD'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
expected=json.loads((Q/'UNBILLED74-NATIVE-LOT-PIN-DELTA.sql').read_text().split('$payload_return74$')[1])[0]['new']
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=json.load(sys.stdin)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY')
 assert c.execute("SELECT prosrc FROM pg_proc WHERE oid='lajur._pin_sumber_lot72(text)'::regprocedure").fetchone()[0]==p['expected_source_body']
 pins=dict(c.execute("SELECT m,lajur._pin_sumber_lot72(m)FROM unnest(ARRAY['opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return'])m").fetchall());pins['_shared']=c.execute('SELECT lajur._pin_bersama_lot72()').fetchone()[0]
 installed=c.execute("SELECT jsonb_build_object('signature',p.oid::regprocedure::text,'definition',pg_get_functiondef(p.oid),'body',p.prosrc,'body_sha256',encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),'attributes',to_jsonb(p)-'prosrc')FROM pg_proc p WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone()[0]
 assert installed['body_sha256']=='1feb0d80f2f11d58630e1b187fa03505257cb02e2eb7717b6892bb3cc27a16bc'
 assert c.execute("SELECT count(*),min(pronargdefaults)FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='_dasar_retur_pengiriman74'").fetchone()==(1,1)
 assert c.execute("SELECT count(*)FROM lajur.peristiwa_penjualan47 WHERE permintaan_id='1e675c9c-9ed2-4eaf-ac1b-65f5ffb90671'").fetchone()==(1,)
 assert len(pins)==10 and all(len(x)==64 and x!='0'*64 for x in pins.values())
print(json.dumps(dict(status='DRAFT_HISTORY_FIXTURE_MAP_READ_ONLY_NOT_REVIEWED_NOT_APPLIED',pins=pins,installed_pin_function=installed,old_create_event_still_once=True,source_body_sha256=hashlib.sha256(p['expected_source_body'].encode()).hexdigest(),financial_write=False,full_ci=False,beta_touched=False)))
'''
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(expected_source_body=expected)),capture_output=True,text=True,timeout=50);assert x.returncode==0,x.stderr
r=json.loads(x.stdout);r.update(operation=m['operation'],history_install_receipt='UNBILLED74-HISTORY-INSTALL.json',history_source_pins=m['history_source_pins']);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ('installed_pin_function',)}))
