"""Build-time code/binary manifest only. No network, app import or database."""
import argparse, hashlib, json, pathlib, re, struct
CONTRACT='050444962c1e3253558ad7aceef24e227840eed0fbd78433f215387a20a6b8d8'
READINESS='bb4718ebce523a58aed7873f5f5b579b29120b088e43426dce878bfea2593ae6'
def digest(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def build(candidate,binary,entry,readiness,boundary):
    if not re.fullmatch('[0-9a-f]{40}',candidate or ''): raise ValueError('Genuine GitHub build candidate missing')
    raw=pathlib.Path(binary).read_bytes()
    if len(raw)<20 or raw[:6]!=b'\x7fELF\x02\x01' or struct.unpack('<H',raw[18:20])[0]!=62:
        raise ValueError('Require built LinuxAMD64 binary')
    if digest(readiness)!=READINESS:raise ValueError('Unreviewed backend readiness source')
    return dict(candidate_sha=candidate,contract_sha256=CONTRACT,
                backend_binary_sha256=hashlib.sha256(raw).hexdigest(),
                backend_readiness_sha256=READINESS,entry_sha256=digest(entry),
                recovery_boundary_sha256=digest(boundary))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',required=True);p.add_argument('--binary',required=True)
    p.add_argument('--entry',required=True);p.add_argument('--readiness',required=True)
    p.add_argument('--boundary',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    result=build(a.candidate,a.binary,a.entry,a.readiness,a.boundary)
    with pathlib.Path(a.out).open('x') as f:json.dump(result,f,sort_keys=True,separators=(',',':'))
if __name__=='__main__':main()
