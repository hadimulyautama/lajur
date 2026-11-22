"""Review-only hosted storage preflight; never creates or modifies state.

Not registered with hosted startup. A mount observation is not proof of
persistence, tenant authorization, backup, restore or readiness.
"""
from dataclasses import dataclass
from uuid import UUID

from django_runtime.hosted_volume_candidate_nov16 import MOUNT
from django_runtime.hosted_volume_mount_candidate_nov16 import (
    MountStructureEvidence, inspect_linux_volume_structure,
)


@dataclass(frozen=True)
class StorageConfig:
    backend: str
    mount: str


@dataclass(frozen=True)
class StorageObservation:
    configuration_valid: bool
    mount_observed_not_readonly: bool
    persistence_verified: bool = False
    restore_verified: bool = False


def load_storage_config(values):
    """Take only explicit trusted process settings; no URL, path or fallback."""
    if (values.get('LAJUR_STORAGE_BACKEND') != 'railway-volume'
            or values.get('LAJUR_STORAGE_MOUNT') != MOUNT):
        raise ValueError('storage configuration unavailable')
    return StorageConfig('railway-volume', MOUNT)


def tenant_attachment_path(config, company_id):
    """Derive a path only from a server-authorized canonical tenant ID.

    This is lexical only, makes no files and does not itself authorize access.
    """
    if not isinstance(config, StorageConfig) or config != StorageConfig('railway-volume',MOUNT):
        raise ValueError('storage configuration unavailable')
    if not isinstance(company_id,str): raise ValueError('tenant unavailable')
    try:
        if str(UUID(company_id)) != company_id: raise ValueError
    except ValueError: raise ValueError('tenant unavailable') from None
    return f'{MOUNT}/companies/{company_id}/attachments'


def observe_storage(values, *, inspector=inspect_linux_volume_structure):
    try:
        load_storage_config(values)
        evidence=inspector()
        mount_ok=isinstance(evidence,MountStructureEvidence) and evidence.mount_read_only is False
        # Neither an injected flag nor mount structure is evidence of a
        # persistent volume, coherent snapshot or successful restore.
        return StorageObservation(True,mount_ok)
    except Exception:
        return StorageObservation(False,False)
