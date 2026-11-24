"""Temporary build-only credentials for the already-installed fixture cluster."""
import json,os,re,secrets,stat,sys
from pathlib import Path
import psycopg
from psycopg import sql

def main():
    if len(sys.argv)!=2:raise ValueError('fixture unavailable')
    root=Path(sys.argv[1]).resolve(strict=True)
    st=root.lstat()
    if root.parent!=Path('/tmp').resolve() or not re.fullmatch(r'lajur-build-smoke\.[A-Za-z0-9]+',root.name) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:
        raise ValueError('fixture unavailable')
    with psycopg.connect(host=str(root),port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as db:
        row=db.execute("SELECT current_database(),session_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num'),current_setting('data_directory')").fetchone()
        if row!=('postgres','postgres',True,'','180007',str(root/'data')):raise ValueError('fixture unavailable')
        roles=('lajur_identity_web','lajur_qa_actor_a','lajur_qa_actor_b')
        passwords={role:secrets.token_urlsafe(32) for role in roles}
        with db.transaction():
            for role in roles:db.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(role),sql.Literal(passwords[role])))
    print(json.dumps(passwords,separators=(',',':')))
if __name__=='__main__':
    try:main()
    except Exception:raise SystemExit('fixture preparation unavailable') from None
