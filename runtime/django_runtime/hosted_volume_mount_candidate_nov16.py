"""Linux mount-structure evidence only; not a persistence/readiness guarantee.

This is intentionally not wired to startup or health. A mounted filesystem
does not prove Railway volume identity, retention, backup, tenant ownership,
write permission, or snapshot consistency. Unsupported platforms fail closed.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import re
import stat

from .hosted_volume_candidate_nov16 import MOUNT


@dataclass(frozen=True)
class MountStructureEvidence:
    mount_id: int
    filesystem: str
    mount_read_only: bool
    persistence_verified: bool = False
    snapshot_verified: bool = False


def _unescape_mount(value: str) -> str:
    # Linux mountinfo escapes whitespace and backslashes as octal sequences.
    if re.search(r'\\(?![0-7]{3})', value):
        raise ValueError('invalid_mountinfo_escape')
    return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), value)


def _select_mount(mountinfo: str, target: str, device: tuple[int, int]) -> tuple[int, str] | None:
    matches = []
    for line in mountinfo.splitlines():
        left, separator, right = line.partition(' - ')
        if not separator:
            continue
        before, after = left.split(), right.split()
        if len(before) < 6 or len(after) < 3:
            continue
        try:
            mountpoint = _unescape_mount(before[4])
        except ValueError:
            return None
        if mountpoint != target:
            continue
        if not before[0].isdecimal() or not re.fullmatch(r'[0-9]+:[0-9]+', before[2]):
            return None
        major, minor = (int(x) for x in before[2].split(':'))
        matches.append((int(before[0]), (major, minor), after[0]))
    if len(matches) != 1:
        return None
    mount_id, observed_device, filesystem = matches[0]
    # Conservative candidates; unsupported or in-memory filesystems stay held.
    if mount_id < 1 or observed_device != device or filesystem not in {'ext4', 'xfs'}:
        return None
    return mount_id, filesystem


def inspect_linux_volume_structure() -> MountStructureEvidence | None:
    """Read the fixed mount from the kernel; do not create or alter files."""
    if os.name != 'posix' or not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_DIRECTORY'):
        return None
    descriptors = []
    try:
        # Open each component without symlink traversal; never create a root.
        fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        descriptors.append(fd)
        for component in MOUNT.strip('/').split('/'):
            fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            descriptors.append(fd)
        info = os.fstat(fd)
        if not stat.S_ISDIR(info.st_mode):
            return None
        with open('/proc/self/mountinfo', encoding='utf-8') as source:
            content = source.read(1024 * 1024 + 1)
        if len(content) > 1024 * 1024:
            return None
        selected = _select_mount(content, MOUNT, (os.major(info.st_dev), os.minor(info.st_dev)))
        if selected is None:
            return None
        flags = os.fstatvfs(fd).f_flag
        return MountStructureEvidence(selected[0], selected[1], bool(flags & os.ST_RDONLY))
    except (OSError, ValueError, AttributeError):
        return None
    finally:
        close_failed = False
        for fd in reversed(descriptors):
            try:
                os.close(fd)
            except OSError:
                close_failed = True
        if close_failed:
            return None
