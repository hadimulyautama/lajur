"""Strict source-only build guard; never reads a database or network."""
import ast
import hashlib
import json
import stat
from pathlib import Path

ROOT=Path(__file__).resolve().parent
EXPECTED_MANIFEST='4ced6a8863e2c55c1555e92814af0cdaa5584b84c8f33189061938370b0919e9'
COMMIT='e8a3bb350bdbe3267a27780d6a6d0bf8bfdd98eb'
TREE='c04903d88221e07d3dc1ba863a800591591be118'

def verify():
    p=ROOT/'source-manifest.json'
    if p.is_symlink() or not p.is_file():raise ValueError('manifest unavailable')
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=EXPECTED_MANIFEST:raise ValueError('manifest mismatch')
    m=json.loads(data)
    if m.get('source_commit')!=COMMIT or m.get('source_tree')!=TREE or m.get('apply_allowed') is not False:raise ValueError('source mismatch')
    expected=m['files'];actual={};dirs=set()
    expected_dirs={parent.as_posix() for name in expected for parent in Path(name).parents if parent.as_posix() not in ('.','runtime')}
    for p in (ROOT/'runtime').rglob('*'):
        if p.is_symlink():raise ValueError('symlink unavailable')
        if p.is_file():
            name=p.relative_to(ROOT).as_posix()
            if stat.S_IMODE(p.stat().st_mode)!=0o644:raise ValueError('file mode mismatch')
            actual[name]=hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.is_dir():dirs.add(p.relative_to(ROOT).as_posix())
        else:raise ValueError('special file unavailable')
    if set(actual)!=set(expected) or dirs!=expected_dirs:raise ValueError('file set mismatch')
    for name,digest in actual.items():
        if digest!=expected[name]['sha256']:raise ValueError('file hash mismatch')
        if name.endswith('.py'):ast.parse((ROOT/name).read_bytes(),filename=name)
    return True
if __name__=='__main__':
    try:
        if not verify():raise ValueError
        print('source-only manifest verified')
    except Exception:raise SystemExit('source verification held') from None
