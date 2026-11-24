"""Run one actual dedicated phase using only signed build-fixture values."""
import json,os,re,stat,sys
from pathlib import Path

def main():
    if len(sys.argv)!=4 or sys.argv[2] not in ('allocate','migrate','authority','seed') or sys.argv[3] not in ('valid','wrong','badseed'):raise ValueError
    root=Path(sys.argv[1]).resolve(strict=True);st=root.lstat()
    if root.parent!=Path('/tmp') or not re.fullmatch(r'lajur-dedicated-smoke\.[A-Za-z0-9]+',root.name) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
    values=json.loads((root/'env.json').read_text());action,mode=sys.argv[2:]
    if mode=='wrong':values['RAILWAY_SERVICE_ID']='fixture-wrong-service'
    if mode=='badseed':values['LAJUR_QA_DEMO_1_PASSWORD']='short'
    import dedicated_disposable_entrypoint
    try:dedicated_disposable_entrypoint.run(action,values)
    except Exception:
        if mode not in ('wrong','badseed'):raise
        print('PASS dedicated fixture '+mode+' rejected',flush=True);return
    if mode!='valid':raise AssertionError('fixture rejection unavailable')
    print('PASS dedicated fixture '+action,flush=True)
if __name__=='__main__':
    try:main()
    except Exception as e:
        name=type(e).__name__
        if name not in ('ValueError','AssertionError','OperationalError','ProgrammingError','IntegrityError','RuntimeError'):name='OTHER'
        state=getattr(e,'sqlstate',None)
        if not isinstance(state,str) or not re.fullmatch(r'[0-9A-Z]{5}',state):state='NONE'
        print('DEDICATED_FIXTURE_FAILURE category='+name+' sqlstate='+state,file=sys.stderr)
        raise SystemExit('dedicated fixture unavailable') from None
