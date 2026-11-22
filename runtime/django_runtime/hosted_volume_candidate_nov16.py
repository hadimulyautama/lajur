"""Lexical staging-volume proposal only; not connected to startup or storage.

No filesystem, mount, tenant authorization, database or restore is verified.
Successful validation must never enable hosted startup.
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


# Deliberately fixed for this experimental single-service staging proposal.
MOUNT = "/data/lajur-staging"


def _uuid(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid_identifier")
    try:
        parsed = str(UUID(value))
    except ValueError:
        raise ValueError("invalid_identifier") from None
    if value != parsed:
        raise ValueError("invalid_identifier")
    return parsed


@dataclass(frozen=True)
class VolumeProposal:
    company_id: str
    attachments: str
    restore: str


def validate_proposal(*, mount: str, company_id: str, attachments: str,
                      restore_id: str, restore: str) -> VolumeProposal:
    """Accept only exact candidate paths; does not inspect or create them."""
    company = _uuid(company_id)
    operation = _uuid(restore_id)
    expected_attachments = f"{MOUNT}/companies/{company}/attachments"
    expected_restore = f"{MOUNT}/restore/{operation}/companies/{company}/attachments"
    if mount != MOUNT:
        raise ValueError("invalid_mount")
    if attachments != expected_attachments:
        raise ValueError("invalid_attachment_path")
    if restore != expected_restore:
        raise ValueError("invalid_restore_path")
    return VolumeProposal(company, attachments, restore)
