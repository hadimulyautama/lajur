"""Explicit one-shot disposable entrypoint, pending a dedicated installer.

No DB server or listener is started here. The root-owned release anchor and
signed receipt are checked first, but they do not themselves grant authority.
The existing installer and all its original default-deny gates remain intact.
"""
import os
import sys
import dedicated_install_context


def run(action, values):
    if action not in ('allocate','migrate','authority','seed','check-credentials','provision-credentials','plan-private') or type(values) is not dict:
        raise ValueError('dedicated installer unavailable')
    import disposable_installer
    # Context is verified and passed explicitly; no installer globals, roles,
    # functions or pins are replaced. Each action reopens the signed inputs.
    with dedicated_install_context.open_context(values) as context:
        if action in ('check-credentials','provision-credentials','plan-private'):
            with disposable_installer._guarded(context.target.receipt,context) as (registry,admin):
                if action=='check-credentials':
                    from dedicated_role_readiness import check
                    check(admin,registry,context)
                elif action=='provision-credentials':
                    from dedicated_role_provision import provision
                    provision(admin,registry,context,values)
                else:
                    from dedicated_private_preflight import prepare
                    return prepare(admin,registry,context,values)
        else:disposable_installer.run(action,context.target.receipt,values,context)


def main():
    try:
        if len(sys.argv)!=2:raise ValueError
        result=run(sys.argv[1],dict(os.environ))
        if sys.argv[1]=='plan-private':
            import json
            print(json.dumps(result,sort_keys=True,separators=(',',':')),flush=True)
        else:print('DEDICATED_DISPOSABLE_PHASE_PASSED',flush=True)
    except Exception:
        raise SystemExit('dedicated installer unavailable') from None


if __name__=='__main__':main()
