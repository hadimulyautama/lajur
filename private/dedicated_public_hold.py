"""Bounded startup hold for public signed evidence, never starts PostgreSQL.

An authorized operator may place one root-owned, non-writable public.json in
/run/lajur-inbox on this exact deployment. It must contain only the named
public signed documents; its values are authenticated by the startup gates.
This module never writes PGDATA, opens a listener, or accepts credentials.
"""
import time
from deployment_evidence import _json,_keys,_read

ROOT='/run/lajur-inbox'
_ANCHOR=('LAJUR_RELEASE_ANCHOR_B64','LAJUR_RELEASE_ANCHOR_SIGNATURE_B64','LAJUR_RELEASE_ANCHOR_SIGNER_B64',
         'LAJUR_RELEASE_RECEIPT_B64','LAJUR_RELEASE_RECEIPT_SIGNATURE_B64','LAJUR_RELEASE_RECEIPT_SIGNER_B64')
_START=('LAJUR_PG_STARTUP_STATEMENT_B64','LAJUR_PG_STARTUP_SIGNATURE_B64','LAJUR_PG_STARTUP_SIGNER_B64')
_PRIVATE=('LAJUR_PG_PRIVATE_PLAN_B64','LAJUR_PG_PRIVATE_SIGNATURE_B64','LAJUR_PG_PRIVATE_SIGNER_B64')


def await_public(values,*,private=False,timeout=600):
    if type(values) is not dict or type(private) is not bool or type(timeout) is not int or not 1<=timeout<=600:
        raise ValueError('public startup evidence unavailable')
    keys=_ANCHOR+_START+(_PRIVATE if private else ())
    present=[key for key in keys if key in values]
    if len(present)==len(keys):return dict(values)
    # Do not combine partially supplied environment evidence with a file.
    if present:raise ValueError('public startup evidence unavailable')
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:raw=_read(ROOT,'public.json',0,524288)
        except FileNotFoundError:
            time.sleep(1);continue
        doc=_json(raw);_keys(doc,keys)
        if any(type(doc[key]) is not str or not doc[key] or len(doc[key])>65536 for key in keys):
            raise ValueError('public startup evidence unavailable')
        result=dict(values);result.update(doc);return result
    raise TimeoutError('public startup evidence unavailable')
