"""Non-network configuration plan, not an authority or a hosted readiness gate."""
from dataclasses import dataclass,field
from pathlib import Path
import re
from authority_tls_files import AuthorityFiles
from flow_endpoint_contract import Endpoint
from storage_preflight import load_storage_config

_SERVICE = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z')
_HANDLE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z')
_TLS_DIR = Path('/run/lajur-authority')


@dataclass(frozen=True,repr=False)
class RuntimePlan:
    endpoint: Endpoint=field(repr=False)
    authority_files: AuthorityFiles=field(repr=False)
    signing_key_id: str=field(repr=False)
    identity_source: str=field(repr=False)
    identity_revision: str=field(repr=False)
    role_source: str=field(repr=False)
    storage: object=field(repr=False)
    # Parsing config does not attest authority, mapping, keys or persistence.
    attested: bool=False


def parse_server_plan(values):
    """Parse only server-provided configuration; never reads a secret or file.

    A valid plan is inert: its handles must be resolved by separately reviewed
    server-only authority and secret providers. No request may supply values.
    """
    try:
        if type(values) is not dict: raise ValueError
        service=values.get('LAJUR_FLOW_SERVICE','')
        port=values.get('LAJUR_FLOW_PORT','')
        path=values.get('LAJUR_FLOW_PERMISSION_PATH','')
        key_id=values.get('LAJUR_FLOW_SIGNING_KEY_ID','')
        revision=values.get('LAJUR_IDENTITY_MAPPING_REVISION','')
        if (not isinstance(service,str) or not _SERVICE.fullmatch(service)
            or not isinstance(port,str) or not port.isascii() or not port.isdecimal()
            or not isinstance(key_id,str) or not _HANDLE.fullmatch(key_id)
            or not isinstance(revision,str) or not _HANDLE.fullmatch(revision)):
            raise ValueError
        if values.get('LAJUR_IDENTITY_SOURCE')!='console-authoritative-v1': raise ValueError
        if values.get('LAJUR_ROLE_SOURCE')!='server-role-binding-v1': raise ValueError
        endpoint=Endpoint(service,service+'.railway.internal',int(port),path)
        storage=load_storage_config(values)
        files=AuthorityFiles(_TLS_DIR,'ca.pem','client.pem','client-key.pem')
        return RuntimePlan(endpoint,files,key_id,'console-authoritative-v1',revision,'server-role-binding-v1',storage)
    except Exception:
        raise ValueError('Server configuration unavailable') from None
