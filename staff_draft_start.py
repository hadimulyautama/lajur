"""Fail-closed staff draft-only startup; no migration or seed on the web."""
import os
import re
from uuid import UUID


def preflight():
    from staff_draft_anchor import QA_TARGET_ID
    from deployment_trust_anchor import CONFIG_KEY_SHA256, RECOVERY_KEY_SHA256, OPENSSL_SHA256, MIGRATION_SHA256
    if (type(QA_TARGET_ID) is not str or str(UUID(QA_TARGET_ID)) != QA_TARGET_ID or
        any(type(x) is not str or re.fullmatch(r'[0-9a-f]{64}',x) is None for x in
            (CONFIG_KEY_SHA256,RECOVERY_KEY_SHA256,OPENSSL_SHA256,MIGRATION_SHA256))):
        raise RuntimeError('draft configuration unavailable')
    os.environ['DJANGO_SETTINGS_MODULE']='draft_only_settings'
    import django
    django.setup()
    from django.conf import settings
    from hosted_profile.registry import current_registry
    from hosted_profile.readiness import draft_ready
    registry=current_registry()
    if registry.target_id != QA_TARGET_ID or registry.public_host != settings.HOST:
        raise RuntimeError('draft target unavailable')
    from verified_standalone import ServerRegistry, _validate
    if type(registry) is not ServerRegistry or not registry.bindings:
        raise RuntimeError('draft scope unavailable')
    _validate(registry)
    if draft_ready() is not True:
        raise RuntimeError('draft readiness unavailable')


def main():
    try:
        port=os.environ.get('PORT','')
        if not re.fullmatch(r'[0-9]{1,5}',port) or not 1 <= int(port) <= 65535:
            raise ValueError
        preflight()
    except Exception:
        raise SystemExit('draft startup held') from None
    os.environ.pop('GUNICORN_CMD_ARGS',None)
    os.execvp('gunicorn',('gunicorn','--workers=1','--timeout=60','--graceful-timeout=30',
        '--forwarded-allow-ips=','--bind=0.0.0.0:'+port,'hosted_profile.wsgi:application'))


if __name__ == '__main__':main()
