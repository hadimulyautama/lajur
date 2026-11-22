"""Read-only Railway mount observation; never attests persistence or restore."""
from dataclasses import dataclass
import re

from storage_preflight import load_storage_config, observe_storage


@dataclass(frozen=True)
class VolumeEvidence:
    declared_identity_matches: bool
    mounted_read_write: bool
    persistence_verified: bool = False
    restore_verified: bool = False


def inspect_volume(values):
    """Observe fixed config and the kernel mount. No paths or data are written."""
    try:
        config = load_storage_config(values)
        expected = values.get('LAJUR_EXPECTED_VOLUME_NAME', '')
        actual = values.get('RAILWAY_VOLUME_NAME', '')
        path = values.get('RAILWAY_VOLUME_MOUNT_PATH', '')
        if not isinstance(expected,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}',expected):
            return VolumeEvidence(False,False)
        if actual != expected or path != config.mount:
            return VolumeEvidence(False,False)
        observed = observe_storage(values)
        return VolumeEvidence(True, observed.configuration_valid and observed.mount_observed_not_readonly)
    except Exception:
        return VolumeEvidence(False,False)


def storage_ready(values):
    evidence = inspect_volume(values)
    # Environment metadata and a mount observation are not attestation,
    # writability across restarts, a coherent backup, or restore evidence.
    return (evidence.declared_identity_matches and evidence.mounted_read_write
            and evidence.persistence_verified and evidence.restore_verified)
