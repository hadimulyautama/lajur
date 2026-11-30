"""Privileged setup of NEW private operator directories; never edits PGDATA or its parent permissions."""
import json,os,pathlib,pwd,re,stat

VOLUME = pathlib.Path('/var/lib/postgresql')
SHARED = VOLUME/'lajur-maintenance'
FEATURE = VOLUME/'lajur-release-indeks32'
LEGACY_OWNER = VOLUME/'.lajur-maintenance-owner.json'
TARGET_KEYS = {'RAILWAY_PROJECT_ID','RAILWAY_ENVIRONMENT_ID','RAILWAY_SERVICE_ID',
               'RAILWAY_DEPLOYMENT_ID','RAILWAY_VOLUME_NAME','RAILWAY_VOLUME_MOUNT_PATH','PGDATA'}


def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def lexists(p):
    return os.path.lexists(p)


def private_directory(p,uid,gid):
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=uid or s.st_gid!=gid or stat.S_IMODE(s.st_mode)!=0o700:
        raise RuntimeError('Existing operator directory identity/mode mismatch; readback only')


def read_marker(p,uid,gid):
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_uid!=uid or s.st_gid!=gid or stat.S_IMODE(s.st_mode)!=0o600:
        raise RuntimeError('Existing operator marker identity/mode mismatch; readback only')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd) as f:
        if os.fstat(f.fileno())!=s:
            raise RuntimeError('Operator marker changed during validation')
        return json.load(f)


def create_private_directory(path,marker_name,scope,uid,gid):
    """Trusted caller selects a new path; no adoption, recursive chown, or cleanup."""
    path.mkdir(mode=0o700,exist_ok=False)
    marker=path/marker_name
    fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(scope,f,sort_keys=True,separators=(',',':'))
        f.flush();os.fchown(f.fileno(),uid,gid);os.fsync(f.fileno())
    os.chown(path,uid,gid,follow_symlinks=False)
    fsync_dir(path);fsync_dir(path.parent)
    private_directory(path,uid,gid)
    if read_marker(marker,uid,gid)!=scope:
        raise RuntimeError('New operator marker mismatch')


def shared_scope(target):
    return {'purpose':'LAJUR_INTERNAL_MAINTENANCE','version':1,
            'target':{k:v for k,v in target.items() if k!='RAILWAY_DEPLOYMENT_ID'}}


def feature_scope(manifest):
    return {'purpose':'LAJUR_LEDGER_INDEX32_BOOTSTRAP','version':1,
            'operation':manifest['operation'],'config_sha256':manifest['config_sha256'],
            'target':manifest['target'],'files':manifest['files']}


def prepare(manifest,expected_target):
    os.umask(0o077)
    if os.geteuid()!=0 or set(expected_target)!=TARGET_KEYS or manifest['target']!=expected_target:
        raise RuntimeError('Require privileged fixed-target preparation')
    if any(os.environ.get(k)!=v for k,v in expected_target.items()):
        raise RuntimeError('Preparation runtime deployment mismatch')
    if expected_target['RAILWAY_VOLUME_MOUNT_PATH']!=str(VOLUME) or expected_target['PGDATA']!='/var/lib/postgresql/18/docker':
        raise RuntimeError('Preparation volume scope mismatch')
    v=VOLUME.lstat()
    if VOLUME.resolve()!=VOLUME or not stat.S_ISDIR(v.st_mode) or not os.path.ismount(VOLUME) or v.st_uid!=0 or stat.S_IMODE(v.st_mode)!=0o755:
        raise RuntimeError('Unexpected existing volume identity/permissions; do not alter them')
    account=pwd.getpwnam('postgres');uid,gid=account.pw_uid,account.pw_gid
    if (uid,gid)!=(999,999):
        raise RuntimeError('Unexpected system postgres identity')
    if not re.fullmatch('[0-9a-f]{32}',manifest['operation']) or not re.fullmatch('[0-9a-f]{64}',manifest['config_sha256']):
        raise RuntimeError('Invalid bootstrap identity')
    if set(manifest['files'])!={'operator_core.py','maintenance_main.py','config.json','migration0032.sql','prepare_directories.py'} or any(not re.fullmatch('[0-9a-f]{64}',v) for v in manifest['files'].values()) or manifest['files']['config.json']!=manifest['config_sha256']:
        raise RuntimeError('Invalid bootstrap source seal')
    if lexists(FEATURE):
        raise RuntimeError('Feature root already exists; inspect receipt, never repeat preparation')
    if lexists(LEGACY_OWNER):
        raise RuntimeError('Legacy maintenance marker present; readback only')
    scope=shared_scope(expected_target)
    if lexists(SHARED):
        private_directory(SHARED,uid,gid)
        if read_marker(SHARED/'scope.json',uid,gid)!=scope or set(p.name for p in SHARED.iterdir())!={'scope.json'}:
            raise RuntimeError('Shared namespace active/foreign/partial; do not adopt or alter')
    else:
        create_private_directory(SHARED,'scope.json',scope,uid,gid)
    create_private_directory(FEATURE,'bootstrap-intent.json',feature_scope(manifest),uid,gid)
    # Only NEW objects were chowned; all parent and PGDATA permissions stay as read.
    now=VOLUME.lstat()
    if (now.st_uid,now.st_gid,stat.S_IMODE(now.st_mode))!=(v.st_uid,v.st_gid,stat.S_IMODE(v.st_mode)):
        raise RuntimeError('Volume permissions changed during preparation')
    return {'status':'PREPARED_NEW_PRIVATE_FEATURE_ROOT','operation':manifest['operation']}
