"""Install operator-supplied TLS material once on a verified dedicated volume.

No certificates or keys are generated or printed. Existing or partial TLS
material is never modified or deleted. The private key remains readable only
by postgres. This does not start a listener or authorize a network change.
"""
import ctypes,errno,hashlib,os,pwd,re,shutil,stat,subprocess,sys
from pathlib import Path
import dedicated_release_attestation as binding
from dedicated_socket_startup import _decode

ROOT=Path('/var/lib/postgresql')
PGDATA=ROOT/'18/docker'
PSQL='/usr/lib/postgresql/18/bin/psql'
HELPER='/usr/local/bin/lajur-tls-preflight'


def _pem(data,kind):
    if type(data) is not bytes or not data or len(data)>131072 or b'\x00' in data:raise ValueError
    if kind=='cert':
        if (not data.strip().startswith(b'-----BEGIN CERTIFICATE-----') or not data.strip().endswith(b'-----END CERTIFICATE-----')
            or data.count(b'-----BEGIN ')!=1 or data.count(b'-----END ')!=1 or b'PRIVATE KEY' in data):raise ValueError
    elif kind=='key':
        heads=(b'-----BEGIN PRIVATE KEY-----',b'-----BEGIN RSA PRIVATE KEY-----',b'-----BEGIN EC PRIVATE KEY-----')
        if sum(data.count(head) for head in heads)!=1 or data.count(b'-----BEGIN ')!=1 or data.count(b'-----END ')!=1:raise ValueError
    else:raise ValueError
    return data


def _check_local_target(target,values):
    if values.get('RAILWAY_VOLUME_MOUNT_PATH')!=str(ROOT):raise ValueError
    for path in (ROOT,ROOT/'18',PGDATA,PGDATA/'global'):
        item=path.lstat()
        if not stat.S_ISDIR(item.st_mode) or path.resolve()!=path:raise ValueError
    item=ROOT.lstat()
    # A root-owned, non-writable-by-postgres parent prevents replacing our
    # temporary directory between validation and atomic publish.
    if item.st_uid!=0 or item.st_mode&0o022:raise ValueError
    if not any(len(fields:=line.split())>4 and fields[4]==str(ROOT) for line in Path('/proc/self/mountinfo').read_text().splitlines()):raise ValueError
    account=pwd.getpwnam('postgres')
    for path in (PGDATA,PGDATA/'global'):
        item=path.lstat()
        if item.st_uid!=account.pw_uid or stat.S_IMODE(item.st_mode)!=0o700:raise ValueError
    for path in (PGDATA/'PG_VERSION',PGDATA/'global'/'pg_control'):
        item=path.lstat()
        if not stat.S_ISREG(item.st_mode) or item.st_uid!=account.pw_uid or stat.S_IMODE(item.st_mode)!=0o600:raise ValueError
    if (PGDATA/'PG_VERSION').read_bytes()!=b'18\n':raise ValueError
    query="BEGIN READ ONLY; SELECT current_database(),session_user,inet_server_addr() IS NULL,current_setting('server_version_num'),current_setting('listen_addresses'),current_setting('data_directory'),(SELECT system_identifier::text FROM pg_catalog.pg_control_system()); ROLLBACK;"
    result=subprocess.run(['/usr/local/bin/gosu','postgres',PSQL,'-X','-w','-q','-A','-t','-F','|','-h','/var/run/postgresql','-p','5432','-U','postgres','-d','postgres','-v','ON_ERROR_STOP=1','-c',query],
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=10,
        env={'PATH':'/usr/lib/postgresql/18/bin:/usr/bin:/bin','HOME':'/tmp','LANG':'C','LC_ALL':'C'})
    expected=('postgres|postgres|t|180007||'+str(PGDATA)+'|'+target.system_identifier+'\n').encode('ascii')
    if result.stdout!=expected:raise ValueError
    return account


def _publish_noreplace(parent_fd,source,target):
    libc=ctypes.CDLL(None,use_errno=True)
    try:rename=libc.renameat2
    except AttributeError:raise ValueError('atomic publish unavailable') from None
    rename.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
    rename.restype=ctypes.c_int
    if rename(parent_fd,os.fsencode(source),parent_fd,os.fsencode(target),1)!=0:
        code=ctypes.get_errno()
        if code in (errno.EEXIST,errno.ENOTEMPTY):raise ValueError('TLS target exists')
        raise ValueError('atomic publish unavailable')


def _stage_publish(root,host,ca_pin,certificate,key,ca,uid,gid,recheck):
    """Validate then publish in one rename; called only on verified target."""
    if os.geteuid()!=0 or not isinstance(root,Path):raise ValueError
    root_stat=root.lstat()
    if not stat.S_ISDIR(root_stat.st_mode) or root.resolve()!=root or root_stat.st_uid!=0 or root_stat.st_mode&0o022:raise ValueError
    if hashlib.sha256(ca).hexdigest()!=ca_pin:raise ValueError
    if os.path.lexists(root/'lajur-tls'):raise ValueError('TLS target exists')
    import secrets
    name='.lajur-tls-staging-'+secrets.token_hex(16);stage=root/name;created=False;identity=None
    parent=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.mkdir(name,0o700,dir_fd=parent);created=True
        directory=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
        try:
            st=os.fstat(directory);identity=(st.st_dev,st.st_ino)
            for filename,data,mode in (('server.crt',certificate,0o644),('server.key',key,0o600),('root.crt',ca,0o644)):
                child=os.open(filename,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode,dir_fd=directory)
                try:
                    os.fchown(child,uid,gid);os.fchmod(child,mode)
                    with os.fdopen(child,'wb') as stream:
                        child=-1;stream.write(data);stream.flush();os.fsync(stream.fileno())
                finally:
                    if child!=-1:os.close(child)
            # Root runs the helper so the staging directory stays inaccessible
            # to postgres until verification has finished; helper checks key uid.
            subprocess.run([HELPER,host,str(stage/'server.crt'),str(stage/'server.key'),str(stage/'root.crt')],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=15,
                env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C'})
            recheck()
            os.fchown(directory,uid,gid);os.fchmod(directory,0o700)
            os.fsync(directory)
            _publish_noreplace(parent,name,'lajur-tls');created=False
            os.fsync(parent)
        finally:os.close(directory)
    finally:
        os.close(parent)
        if created and identity is not None:
            try:
                st=stage.lstat()
                if stat.S_ISDIR(st.st_mode) and (st.st_dev,st.st_ino)==identity:shutil.rmtree(stage)
            except FileNotFoundError:pass


def materialize(values):
    if os.geteuid()!=0 or type(values) is not dict:raise ValueError('TLS material unavailable')
    try:
        target=binding.load(values)
        certificate=_pem(_decode(values,'LAJUR_PG_TLS_SERVER_CERT_B64',131072),'cert')
        key=_pem(_decode(values,'LAJUR_PG_TLS_SERVER_KEY_B64',131072),'key')
        ca=_pem(_decode(values,'LAJUR_PG_TLS_CA_B64',131072),'cert')
        account=_check_local_target(target,values)
        def recheck():
            if binding.load(values)!=target:raise ValueError
            _check_local_target(target,values)
        _stage_publish(ROOT,target.host,target.ca_sha256,certificate,key,ca,account.pw_uid,account.pw_gid,recheck)
    except Exception:raise ValueError('TLS material unavailable') from None


def main():
    if len(sys.argv)!=1:raise SystemExit('TLS material unavailable')
    try:materialize(dict(os.environ))
    except Exception:raise SystemExit('TLS material unavailable') from None
    print('DEDICATED_TLS_MATERIAL_INSTALLED',flush=True)
if __name__=='__main__':main()
