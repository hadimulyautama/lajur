from pathlib import Path
import json,hashlib,copy,sys
root=Path(sys.argv[1]).resolve()
plan=json.loads(Path(sys.argv[2]).read_text())
checks=[]
def ok(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(dict(name=name,status='PASS'))
def resolve(role,selected):
    expected={'database':'/rebuild/railway-pg.json','web':'/railway.json'}[role]
    if selected!=expected:raise ValueError('Wrong config selected for service role')
    cfg=json.loads((root/selected.lstrip('/')).read_text())
    if role=='database':
        if cfg['build']!={'builder':'DOCKERFILE','dockerfilePath':'rebuild/Dockerfile.pg-runtime'}:raise ValueError('Not database builder')
        if cfg['deploy']!={'startCommand':'/usr/local/bin/lajur-pg-start','numReplicas':1,'restartPolicyType':'NEVER'}:raise ValueError('Not database lifecycle')
    return cfg
db=resolve('database',plan['selected_config']);web=resolve('web','/railway.json')
ok('Dedicated database config selects only PostgreSQL Dockerfile',db['build']['dockerfilePath']=='rebuild/Dockerfile.pg-runtime')
ok('Web config remains independent',web['build']['dockerfilePath']=='rebuild/Dockerfile')
ok('DB startup has no web health route or Python web command','healthcheckPath'not in db['deploy'] and db['deploy']['startCommand']=='/usr/local/bin/lajur-pg-start')
for role,path in [('database','/railway.json'),('database',''),('web','/rebuild/railway-pg.json')]:
    try:resolve(role,path)
    except ValueError:ok('Reject mismatched config '+repr((role,path)),True)
    else:raise AssertionError('Incorrect selection accepted')
args=plan['proposed_arguments']
ok('Only exact existing Lajur Beta service targeted',args['projectId']==plan['project'] and args['environmentId']==plan['environment'] and args['serviceId']==plan['service'])
ok('Proposal stages only config-file selection',set(args)=={'projectId','environmentId','serviceId','railwayConfigFile','staged'} and args['staged']is True)
ok('Proposal never stages flags schema sources volumes or resource limits',not(set(args)&{'variables','commitSha','source','volumeMounts','limits'}))
seal=json.loads((root/'rebuild/qa/startup108/FINAL-SOURCE.json').read_text())
for name in ['.dockerignore','rebuild/Dockerfile.pg-runtime','rebuild/pg-start.sh','rebuild/app/startup75.py','rebuild/tools/build_startup75_artifact.py','rebuild/tools/maintenance_core.py']:
    ok('Existing native-tested artifact unchanged: '+name,hashlib.sha256((root/name).read_bytes()).hexdigest()==seal['sha256'][name])
docker=(root/db['build']['dockerfilePath']).read_text()
ok('Database Dockerfile entrypoint matches PG lifecycle','ENTRYPOINT ["/usr/local/bin/lajur-pg-start"]'in docker and 'postgres:18.7-bookworm@sha256:'in docker and 'cargo build'not in docker)
result=dict(status='VERIFIED_PRIVATE_CONFIG_SELECTION_PREFLIGHT',checks=checks,hosted_changes=False,database_started=False,temporary_runtime_fixture_created=False,full_ci=False,native_build_executed=False,provider_selection_verified=False)
print(json.dumps(result,indent=2))
