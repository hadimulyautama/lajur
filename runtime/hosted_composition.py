"""Unregistered server-only composition; preparation never enables hosted start.

Inputs are supplied by trusted bootstrap code, not request data. This module
cannot attest live DNS, endpoint contract, CA provenance, client credentials,
resolver authority, schema, restore, or public ingress. The hard 503 boundary
remains mandatory until those dependencies are independently verified.
"""
from dataclasses import dataclass,field
import inspect
from pathlib import Path
from authority_tls_files import load_authority_context
from flow_endpoint_contract import Endpoint
from flow_permission_transport import StrictHTTPSTransport,PermissionClient
from flow_provider_factory import make_repository_provider
from django_runtime.shared_ledger_service import make_bound_ledger
from release_wiring import candidate_settings
from storage_preflight import load_storage_config
from server_role_resolver import make_server_role_resolver
from lajur.authority_fence import AuthorityFence
from lajur.approval_inventory import ApprovedInventory, _install_inventory

@dataclass(frozen=True,repr=False)
class PreparedRuntime:
    provider: object=field(repr=False)
    ledger: object=field(repr=False)


def _async_callable(value):
    return inspect.iscoroutinefunction(value) or inspect.iscoroutinefunction(getattr(value,'__call__',None))


def prepare_runtime(*,server_values,endpoint,authority_files,sign_query,mapping_repository,
                    server_role_entries,allowed_roles,specs,timeout,fence,approval_inventory):
    """Construct fixed consumers only; do not connect, install, or open routes."""
    if type(server_values) is not dict:
        raise ValueError('Server configuration unavailable')
    # Validate canonical host, DB identity, worker-off and fixed storage; does
    # not prove any live infrastructure and must never be logged.
    candidate_settings(server_values)
    storage=load_storage_config(server_values)
    # Models require Django's app registry; bootstrap must configure it first.
    from django_runtime.console_mapping_repository import MappingRepository
    if (not isinstance(endpoint,Endpoint) or not _async_callable(sign_query)
        or type(mapping_repository) is not MappingRepository or not isinstance(fence,AuthorityFence)
        or type(approval_inventory) is not ApprovedInventory):
        raise ValueError('Authority configuration unavailable')
    tls_context=load_authority_context(authority_files)
    # No injected transport or request/header field; endpoint and TLS context
    # are fixed by trusted startup code. No networking occurs during creation.
    transport=StrictHTTPSTransport(endpoint,timeout,tls_context,endpoint.host)
    client=PermissionClient(transport,sign_query,timeout)
    provider=make_repository_provider(mapping_repository,client.sync_reader())
    resolve_role=make_server_role_resolver(server_role_entries,mapping_repository.membership_active)
    ledger=make_bound_ledger(resolve_role,allowed_roles,Path(storage.mount),specs,provider,fence=fence)
    _install_inventory(approval_inventory)
    return PreparedRuntime(provider,ledger)
