"""Explicit one-shot disposable entrypoint, pending a dedicated installer.

No DB server or listener is started here. The root-owned release anchor and
signed receipt are checked first, but they do not themselves grant authority.
The existing installer and all its original default-deny gates remain intact.
"""
import os
import sys
import dedicated_release_attestation as attestation


def run(action, values):
    if action not in ('allocate','migrate','authority','seed') or type(values) is not dict:
        raise ValueError('dedicated installer unavailable')
    target=attestation.load(values)
    # Do not assign or replace any installer globals, roles, functions or pins.
    # Its additional target, role, cluster and marker guards must all pass.
    import disposable_installer
    disposable_installer.run(action,target.receipt,values)


def main():
    try:
        if len(sys.argv)!=2:raise ValueError
        run(sys.argv[1],dict(os.environ))
        print('DEDICATED_DISPOSABLE_PHASE_PASSED',flush=True)
    except Exception:
        raise SystemExit('dedicated installer unavailable') from None


if __name__=='__main__':main()
