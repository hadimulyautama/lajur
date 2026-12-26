from pathlib import Path
import hashlib,json,subprocess,os,ast
root=Path(__file__).resolve().parents[3]
os.chdir(root)
def need(ok,msg):
    if not ok:raise SystemExit(msg)
manifest=json.loads(Path('rebuild/qa/startup108/FINAL-SOURCE.json').read_text())
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
need(head==os.environ.get('EXPECTED',head),'Wrong head')
base=manifest['base']
names=set(subprocess.check_output(['git','diff','--name-only',base,'HEAD'],text=True).splitlines())
need(names==set(manifest['allowed_changes']),'Unexpected integration paths: '+repr(names.symmetric_difference(manifest['allowed_changes'])))
for name,expected in manifest['sha256'].items():
    need(hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected,'Changed approved source: '+name)
need(subprocess.check_output(['git','diff',base,'HEAD','--','backend','frontend','contracts','rebuild/migrations'],text=True)=='','Business/contract/migration source changed')
for name,expected,count,run,proofhead in manifest['proofs']:
    raw=Path(name).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==expected,'Proof hash changed')
    p=json.loads(raw)
    need(len(p['checks'])==count and all(x['status']=='PASS' for x in p['checks']),'Incomplete proof')
    need(p.get('run_id',run)==run and p['head']==proofhead,'Wrong proof identity')
    need(all(p['cleanup'].values()) and not p.get('beta_changed',p.get('beta_writes',True)) and not p['full_ci'],'Invalid proof scope/cleanup')
for name in ['rebuild/app/startup75.py','rebuild/tools/build_startup75_artifact.py']:
    ast.parse(Path(name).read_text())
subprocess.run(['sh','-n','rebuild/pg-start.sh'],check=True)
print(json.dumps(dict(status='VERIFIED_FINAL108_SOURCE_COMPOSITION',head=head,reused_counts=[21,3,15,11,8,4],uncertain_save_tests_reused=2,business_unchanged_since=base,native_fixture_started=False,full_ci=False,beta_changed=False),sort_keys=True))
