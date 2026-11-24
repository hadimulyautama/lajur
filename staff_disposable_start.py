"""Disposable draft runtime: verified public CA before Django; no migrations."""
import os,re,shutil
from uuid import UUID


def _release_preflight_inputs():
    # Gunicorn is started with exec, which skips Python atexit callbacks. Drop
    # the preflight copy of secret material; the new process rematerializes it.
    import pilot_registry_installation as installation
    state=installation._STATE
    if state is None:raise ValueError('disposable startup unavailable')
    root=state.root
    state.cleanup()
    if root.exists() or root.is_symlink():raise ValueError('disposable startup unavailable')
    installation._STATE=None


def preflight():
    import staff_disposable_anchor as anchor
    from deployment_trust_anchor import CONFIG_KEY_SHA256,OPENSSL_SHA256
    if (type(anchor.TARGET_ID) is not str or str(UUID(anchor.TARGET_ID))!=anchor.TARGET_ID or
        any(type(v) is not str or not re.fullmatch(r'[0-9a-f]{64}',v) for v in (anchor.RECEIPT_SHA256,anchor.CA_SHA256,CONFIG_KEY_SHA256,OPENSSL_SHA256))):
        raise ValueError('disposable startup unavailable')
    from hosted_profile.disposable_ca import prepare
    root,path=prepare(os.environ,anchor.CA_SHA256)
    try:
        os.environ['LAJUR_HOSTED_IDENTITY_CA']=str(path)
        os.environ['DJANGO_SETTINGS_MODULE']='disposable_settings'
        import django;django.setup()
        from django.conf import settings
        from hosted_profile.registry import current_registry
        from hosted_profile.readiness import draft_ready
        registry=current_registry()
        if registry.target_id!=anchor.TARGET_ID or registry.public_host!=settings.HOST or registry.target.ca_sha256!=anchor.CA_SHA256:
            raise ValueError
        if len(registry.bindings)!=2 or len({b.company for b in registry.bindings})!=2 or not draft_ready():raise ValueError
        _release_preflight_inputs()
        return root
    except BaseException:
        os.environ.pop('LAJUR_HOSTED_IDENTITY_CA',None)
        shutil.rmtree(root);raise


def main():
    try:
        port=os.environ.get('PORT','')
        if not re.fullmatch(r'[0-9]{1,5}',port) or not 1<=int(port)<=65535:raise ValueError
        root=preflight()
    except Exception:raise SystemExit('disposable startup held') from None
    os.environ.pop('GUNICORN_CMD_ARGS',None)
    try:
        os.execvp('gunicorn',('gunicorn','--workers=1','--timeout=60','--graceful-timeout=30','--forwarded-allow-ips=','--bind=0.0.0.0:'+port,'hosted_profile.wsgi:application'))
    except OSError:
        os.environ.pop('LAJUR_HOSTED_IDENTITY_CA',None)
        shutil.rmtree(root);raise SystemExit('disposable startup held') from None
if __name__=='__main__':main()
