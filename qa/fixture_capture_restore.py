"""Synthetic-only baseline engine. Never accepts a Railway target or receipt.

Clusters are started and stopped separately by the existing disposable fixture.
The caller supplies a locally pinned CLI backend and ephemeral encryption pins.
No result from this module authorizes an installation or is sent externally.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from uuid import UUID

from baseline_envelope import MAX_ARCHIVE_BYTES, encrypt_archive, validate_envelope

SOURCE='00000000-0000-4000-8000-000000000001'
RESTORE='00000000-0000-4000-8000-000000000002'
ROOT=Path(__file__).resolve().parent
SQL_PINS={'default_acl.sql':'15695dac7ca31fe6a8c7d422a14c25efef1669475173a2e3dd40fbd317f34ddf',
          'empty_catalog.sql':'9e16c91b0a7f9e3f44791c5cf0e9d0bd9d132e853c49bec57a1c7069db0a2e38'}


def _fixtures(root,source_id,restore_id):
    if source_id!=SOURCE or restore_id!=RESTORE or source_id==restore_id:
        raise ValueError('fixture identity unavailable')
    path=Path(root)
    if (not path.is_absolute() or path.resolve()!=path or path.parent!=Path(tempfile.gettempdir()).resolve()
        or not re.fullmatch(r'lajur-baseline-fixture\.[A-Za-z0-9_-]+',path.name)):
        raise ValueError('fixture root unavailable')
    st=path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:
        raise ValueError('fixture root unavailable')
    for name in ('one','two'):
        container=path/name
        st=container.lstat()
        if container.resolve()!=container or not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:
            raise ValueError('fixture path unavailable')
        for part in ('data','socket'):
            item=path/name/part
            st=item.lstat()
            if item.resolve()!=item or not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:
                raise ValueError('fixture path unavailable')
    return path


def _verified_sql():
    contents={}
    for name,pin in SQL_PINS.items():
        path=ROOT/name
        if path.is_symlink() or not path.is_file():raise ValueError('fixture SQL unavailable')
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin:raise ValueError('fixture SQL unavailable')
        contents[name]=data
    return contents


def run_fixture(root,source_id,restore_id,recipient,backend,decrypt_archive):
    """Capture, encrypt and restore *only* named disposable fixture clusters.

    The backend must run fixed binaries with bounded output and no network.
    Its identity checks and every query must complete successfully. Returned
    receipts are marked fixture-only, unsigned, and incompatible with release.
    """
    if not callable(decrypt_archive):raise ValueError('fixture restore provider unavailable')
    root=_fixtures(root,source_id,restore_id); sql=_verified_sql()
    validate_envelope(recipient)
    source=root/'one';destination=root/'two'
    if backend.server_identity(source)!=('postgres','postgres',True,'','180007',str(source/'data')):
        raise ValueError('source fixture unavailable')
    if backend.server_identity(destination)!=('postgres','postgres',True,'','180007',str(destination/'data')):
        raise ValueError('restore fixture unavailable')
    def catalog(cluster):
        return (backend.read_sql(cluster,'postgres',sql['default_acl.sql'])=='1' and
                backend.read_sql(cluster,'postgres',sql['empty_catalog.sql'])=='1' and
                backend.read_sql(cluster,'template1',sql['empty_catalog.sql'])=='1')
    if not catalog(source) or not catalog(destination):raise ValueError('fixture catalog unavailable')
    encrypted={};digests={}
    for database in ('postgres','template1'):
        archive=backend.dump_schema(source,database,MAX_ARCHIVE_BYTES)
        if type(archive) is not bytes or not 1<=len(archive)<=MAX_ARCHIVE_BYTES:
            raise ValueError('fixture archive unavailable')
        ciphertext,digest=encrypt_archive(archive,recipient)
        recovered=decrypt_archive(ciphertext,database)
        if (type(recovered) is not bytes or not 1<=len(recovered)<=MAX_ARCHIVE_BYTES
            or hashlib.sha256(recovered).hexdigest()!=digest):
            raise ValueError('fixture archive mismatch')
        backend.restore_schema(destination,database,recovered)
        encrypted[database]=ciphertext;digests[database]=digest
    if not catalog(destination) or not catalog(source):raise ValueError('fixture postcheck unavailable')
    catalog_record={'scope':'fixture-only','source':SOURCE,'version':180007,
                    'default_acl':True,'empty':True,'no_authority_keys':True}
    receipt={'scope':'fixture-only-nonauthorizing','signed':False,'source':SOURCE,'restore':RESTORE,
             'archive_sha256':digests,'catalog':True,'isolation':True,'no_authority_keys':True,'empty_target':True}
    return encrypted,(json.dumps(catalog_record,sort_keys=True,separators=(',',':'))+'\n').encode(),receipt
