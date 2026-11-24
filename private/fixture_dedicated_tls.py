"""Loopback-only TLS smoke for the signed synthetic dedicated fixture."""
import base64,json,os,re,stat,sys
from pathlib import Path
import psycopg


def main():
    if len(sys.argv)!=2:raise ValueError
    root=Path(sys.argv[1]).resolve(strict=True);st=root.lstat()
    if root.parent!=Path('/tmp') or not re.fullmatch(r'lajur-dedicated-smoke\.[A-Za-z0-9]+',root.name) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
    values=json.loads((root/'env.json').read_text())
    registry=json.loads(base64.b64decode(values['LAJUR_CONFIG_JSON_B64'],validate=True))
    base=dict(host='fixture-beta.railway.internal',hostaddr='::1',port=55443,dbname='lajur_pilot_qa',sslmode='verify-full',sslrootcert=str(root/'ca.crt'),connect_timeout=3)
    roles=(('lajur_identity_web','LAJUR_PILOT_IDENTITY_PASSWORD'),('lajur_qa_actor_a','LAJUR_LEDGER_0_PASSWORD'),('lajur_qa_actor_b','LAJUR_LEDGER_1_PASSWORD'))
    for role,name in roles:
        with psycopg.connect(**base,user=role,password=values[name],autocommit=True) as conn:
            if not conn.pgconn.ssl_in_use or conn.execute('SELECT session_user,current_database()').fetchone()!=(role,'lajur_pilot_qa'):raise ValueError
            if role!='lajur_identity_web':
                selected=[b for b in registry['bindings'] if b['role']==role]
                if len(selected)!=1:raise ValueError
                b=selected[0]
                if conn.execute('SELECT lajur_private.current_company()::text,lajur_private.current_actor()::text').fetchone()!=(b['company'],b['actor']):raise ValueError
                if conn.execute('SELECT DISTINCT company_id::text FROM ledger.accounts').fetchall()!=[(b['company'],)]:raise ValueError
    def denied(config,role,password):
        try:
            conn=psycopg.connect(**config,user=role,password=password,connect_timeout=3)
        except psycopg.OperationalError:return
        conn.close();raise ValueError('fixture connection unexpectedly accepted')
    wrong=dict(base);wrong['host']='wrong.railway.internal';wrong.pop('connect_timeout')
    denied(wrong,'lajur_identity_web',values['LAJUR_PILOT_IDENTITY_PASSWORD'])
    wrong=dict(base);wrong['sslrootcert']=str(root/'wrong.crt');wrong.pop('connect_timeout')
    denied(wrong,'lajur_identity_web',values['LAJUR_PILOT_IDENTITY_PASSWORD'])
    wrong=dict(base);wrong['sslmode']='disable';wrong.pop('connect_timeout')
    denied(wrong,'lajur_identity_web',values['LAJUR_PILOT_IDENTITY_PASSWORD'])
    wrong=dict(base);wrong.pop('connect_timeout')
    denied(wrong,'lajur_qa_migrator',values['LAJUR_QA_MIGRATOR_PASSWORD'])
    print('PASS dedicated synthetic TLS verify-full and wrong host CA plaintext migrator denial',flush=True)
if __name__=='__main__':
    try:main()
    except Exception as e:
        category=type(e).__name__
        if category not in ('ValueError','AssertionError','OperationalError','ProgrammingError','IntegrityError'):category='OTHER'
        print('DEDICATED_TLS_FIXTURE_FAILURE category='+category,file=sys.stderr)
        raise SystemExit('dedicated TLS fixture unavailable') from None
