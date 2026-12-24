"""Normal Railway start wiring; never migrates a database."""
import hashlib,json,pathlib,os,sys
ROOT=pathlib.Path('/app/release')
def command(mode,manifest,raw,entry):
    if mode not in ('startup','recover'):raise ValueError('No installer mode in application service')
    return [sys.executable,'-B',str(entry),mode,
            '--entry-sha256',manifest['entry_sha256'],
            '--manifest',str(ROOT/'application432.json'),
            '--manifest-sha256',hashlib.sha256(raw).hexdigest()]
def main():
    mode=sys.argv[1] if len(sys.argv)==2 else 'startup'
    raw=(ROOT/'application432.json').read_bytes();manifest=json.loads(raw)
    args=command(mode,manifest,raw,ROOT/'beta77_entry432.py')
    # Child verifies actual target, candidate/binary and unchanged readiness.
    # The existing launcher inherits all ordinary auth/session/CSRF settings.
    os.execv(sys.executable,args)
if __name__=='__main__':main()
