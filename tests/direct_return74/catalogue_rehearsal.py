"""Compile candidate catalogues under rollback. This never authorizes its pins.
An independent review and an exact final package are required before sealing.
"""
from pathlib import Path
import sys,json,hashlib,subprocess,argparse
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';sys.path.insert(0,str(W/'rebuild/tools'));sys.path.insert(0,str(W/'rebuild'))
import financial74_source as source
from biaya69_bundle import bind
from migrasi_indeks_buku_besar import BASE_CATALOG
from app import payment_correction_startup73 as before
m=json.loads((Q/'FIXTURE74-SOURCE73-catalogue1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74';parser=argparse.ArgumentParser();parser.add_argument('--attempt',default='1');parser.add_argument('--sealed-fixture',action='store_true');args=parser.parse_args();assert args.attempt.isdigit();suffix=''if args.attempt=='1'else'-v'+args.attempt;prefix='CATALOGUE74-SEALED-FIXTURE'if args.sealed_fixture else'CATALOGUE74-DRAFT';o=Q/(prefix+suffix+'.json');assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
raw,sha,_,modules=source.probe_source();probe_sha=sha
if args.sealed_fixture:
 raw,module,_,modules=source.assembled(purpose='fixture');sha=module[1]
assert len(modules)==70
checks=list(before.catalogue_checks());assert len({hashlib.sha256(x[0].encode()).hexdigest()for x in checks})==len(checks)
new_functions=tuple(dict.fromkeys(before.FUNCTIONS+('_replay_pelunasan74','_komponen_pajak74','_anggaran_pajak_dp74','_id_baris_retur74','_header_penyelesaian74','_sumber_retur_stok74','registri_inti_keuangan74','bayar_item_biaya','balik_pembayaran_item_biaya','_simpan_pembayaran27','terima_faktur_jasa','koreksi_penerimaan_jasa','simpan_penerimaan47','_snapshot_balik_pembelian26')))
new_tables=tuple(dict.fromkeys(before.TABLES+('asal_baris_retur74',)))
import re
catalog,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(new_tables))+")",before.CATALOG,count=1);assert n==1
catalog,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(new_functions))+")",catalog,count=1);assert n==1

def one(q):return '('+q.rstrip().rstrip(';')+')'
def observe(phase):
 return '\n'.join("SELECT jsonb_build_object('phase','"+phase+"','index',"+str(i)+",'value',"+one(bind(q,p))+');'for i,(q,p,e)in enumerate(checks))+'\n'
snap="SELECT jsonb_build_object('phase','facts','value',jsonb_build_object('tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'markers',(SELECT count(*)FROM lajur.migrasi_modul)));"
sql='BEGIN READ ONLY;'+snap+observe('before')+'ROLLBACK;\nBEGIN;SET LOCAL statement_timeout=\'20s\';\n'+raw+"\nSET LOCAL ROLE lajur_pilot_owner;INSERT INTO lajur.migrasi_modul VALUES('"+source.VERSION+"','"+sha+"');\nSET LOCAL ROLE postgres;\n"+observe('after')
mods=','.join("'"+v+"'"for v in source.MODULES)
sql+="SELECT jsonb_build_object('phase','pins','value',(SELECT jsonb_object_agg(x,lajur._pin_sumber_lot72(x))FROM unnest(ARRAY["+mods+"])x)||jsonb_build_object('_shared',lajur._pin_bersama_lot72()));\n"
sql+="SELECT jsonb_build_object('phase','new_catalogue','value',"+one(catalog)+");\nSELECT jsonb_build_object('phase','core','value',"+one(BASE_CATALOG)+");\nROLLBACK;BEGIN READ ONLY;"+snap+observe('rollback')+'ROLLBACK;'
r=dict(status='INTENT_UNSEALED_ROLLBACK_METADATA_ONLY',source_input_sha256=probe_sha,source_sha256=sha,sealed_fixture=args.sealed_fixture,full_ci=False,beta_touched=False,not_authorized_for_apply=True)
o.write_text(json.dumps(r,indent=2)+'\n');p=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=120)
(Q/(prefix+suffix+'.stdout.log')).write_text(p.stdout);(Q/(prefix+suffix+'.stderr.log')).write_text(p.stderr);r.update(exit=p.returncode,stderr_sha256=hashlib.sha256(p.stderr.encode()).hexdigest());o.write_text(json.dumps(r,indent=2)+'\n')
if p.returncode:r['status']='FAIL_METADATA_REHEARSAL_ROLLED_BACK';o.write_text(json.dumps(r,indent=2)+'\n');print(p.stderr[:2200]);raise SystemExit(p.returncode)
v=[json.loads(x)for x in p.stdout.splitlines()if x.strip()];facts=[x['value']for x in v if x['phase']=='facts'];assert len(facts)==2 and facts[0]==facts[1]
phases={phase:{x['index']:x['value']for x in v if x['phase']==phase}for phase in ['before','after','rollback']}
assert phases['before']==phases['rollback'] and len(phases['before'])==len(checks)
for i,(q,params,expected)in enumerate(checks):assert phases['before'][i]==expected,(i,hashlib.sha256(q.encode()).hexdigest(),phases['before'][i],expected)
if args.sealed_fixture:
 assert next(x['value']for x in v if x['phase']=='pins')==json.loads(source.PIN_PATH.read_text())['pins'],'Observed catalogue pins differ from reviewed map'
r.update(status='PASS_SEALED_MAP_FINAL_CATALOGUE_ROLLBACK_FIXTURE_ONLY'if args.sealed_fixture else'DRAFT_ROLLBACK_CATALOGUES_MEASURED_NOT_REVIEWED',facts_unchanged=facts[0]==facts[1],before_facts=facts[0],pins=next(x['value']for x in v if x['phase']=='pins'),catalogue=next(x['value']for x in v if x['phase']=='new_catalogue'),core=next(x['value']for x in v if x['phase']=='core'),tables=new_tables,functions=new_functions,checks=[dict(query_sha256=hashlib.sha256(q.encode()).hexdigest(),before=expected,after=phases['after'][i])for i,(q,params,expected)in enumerate(checks)])
o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','source_input_sha256','facts_unchanged','catalogue','core','pins']}))
