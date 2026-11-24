"""Gates for preparing web after a separately verified disposable DB restart.
No Railway writes and no printing of patch payloads.
"""
import orchestrate_release as release

WEB_SHA='9887c3f5d34557765192982db7c800fccc259bdd'
DB_SHA='217c28a1ba076b7b6986493c98e02b68ad0bcc2e'
DB_BRANCH='release/lajur-postgres-runtime'
INITIAL='8b9cddd9-a4b2-49ae-8af7-651cc51f339e'
REMOVE=frozenset({'LAJUR_PILOT_IDENTITY_PASSWORD','LAJUR_PILOT_A_ROLE_PASSWORD','LAJUR_PILOT_B_ROLE_PASSWORD','LAJUR_PILOT_A_LOGIN_PASSWORD','LAJUR_PILOT_B_LOGIN_PASSWORD'})
ACTION='LAJUR_PILOT_ACTION'

def cleanup_patch():
    variables={x:None for x in REMOVE}
    variables[ACTION]={'value':'verify-existing'}
    return {'services':{release.DB:{'variables':variables}}}

def check_cleanup_readback(staged, submitted):
    if submitted != cleanup_patch(): raise ValueError('cleanup source mismatch')
    if staged.get('environment',{}).get('id') != release.ENVIRONMENT or staged.get('destructive') is not False or staged.get('sharedVariables') != [] or staged.get('privateNetworkDisabled') is not None: raise ValueError('cleanup scope mismatch')
    patch=staged.get('staged') or {}
    if patch.get('status')!='STAGED' or not patch.get('patchId'): raise ValueError('cleanup not staged')
    resources=staged.get('resources')
    if not isinstance(resources,list) or len(resources)!=1: raise ValueError('cleanup resource mismatch')
    resource=resources[0]
    if resource.get('id')!=release.DB or resource.get('kind')!='service' or resource.get('action')!='update': raise ValueError('cleanup target mismatch')
    seen={}
    prefix='services.'+release.DB+'.variables.'
    for change in resource.get('changes',[]):
        path=change.get('path','')
        if not path.startswith(prefix) or change.get('destructive') is True: raise ValueError('unexpected cleanup change')
        name=path[len(prefix):]
        if name in seen: raise ValueError('duplicate cleanup change')
        seen[name]=change.get('type')
    if set(seen)!=REMOVE|{ACTION} or any(seen[n]!='removed' for n in REMOVE) or seen[ACTION]!='updated': raise ValueError('cleanup changes incomplete')
    # Values are redacted in staged readback. Verify the action from the exact
    # submitted payload above and prove execution via the restart marker later.
    return patch['patchId']

def web_patch(master,receipt,status,config,logs,restarted_deployment_id):
    public=release.verify_receipt(master,receipt)
    if public['commit']!=WEB_SHA: raise ValueError('receipt source mismatch')
    if status.get('project',{}).get('id')!=release.PROJECT or status.get('environment',{}).get('id')!=release.ENVIRONMENT or status.get('environment',{}).get('name')!='accounting' or status['environment'].get('stagedChanges') is not None or status.get('pendingWork')!=[]: raise ValueError('environment mismatch')
    services=status.get('services')
    if not isinstance(services,list) or {s.get('id') for s in services}!={release.DB,release.WEB}: raise ValueError('service mismatch')
    db=next(s for s in services if s.get('id')==release.DB)
    latest=db.get('latestDeployment') or {}
    if not restarted_deployment_id or restarted_deployment_id==INITIAL or latest.get('id')!=restarted_deployment_id or latest.get('status')!='SUCCESS': raise ValueError('restart not verified')
    volumes=db.get('volumes')
    if not isinstance(volumes,list) or len(volumes)!=1 or volumes[0].get('id')!=release.VOLUME or volumes[0].get('mountPath')!='/var/lib/postgresql': raise ValueError('volume mismatch')
    if config.get('service',{}).get('id')!=release.DB or config.get('environment',{}).get('id')!=release.ENVIRONMENT or config.get('staged') is not None: raise ValueError('database config mismatch')
    cfg=config.get('config') or {}; source=cfg.get('source') or {}
    if source.get('repo')!=release.REPO or source.get('branch')!=DB_BRANCH or source.get('commitSha')!=DB_SHA or source.get('image') is not None: raise ValueError('database source mismatch')
    if (cfg.get('build') or {}).get('dockerfilePath')!='rebuild/Dockerfile.pg-runtime' or (cfg.get('deploy') or {}).get('startCommand')!='/usr/local/bin/lajur-pg-start': raise ValueError('database runtime mismatch')
    names=config.get('variableNames')
    if not isinstance(names,list) or REMOVE.intersection(names) or ACTION not in names: raise ValueError('cleanup not complete')
    if logs.get('deploymentId')!=restarted_deployment_id or logs.get('status')!='SUCCESS': raise ValueError('restart log mismatch')
    messages=[x.get('message','') for x in logs.get('deploy',[]) if isinstance(x,dict)]
    if not all(any(marker in message for message in messages) for marker in ('STAGE scope_ready','STAGE tls_verified','STAGE existing_installation_verified','STAGE installation_complete','database system is ready to accept connections')): raise ValueError('restart evidence incomplete')
    return release.build_web_patch(master,receipt)
