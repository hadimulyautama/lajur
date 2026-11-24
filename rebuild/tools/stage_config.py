"""Prepare a sealed, staged configuration for the two existing Lajur services.

Only use with an authenticated executor and a fresh trusted Railway status
obtained by the calling orchestrator. The utility never deploys. It refuses
unknown status, pending changes and unexpected mounts. Passwords are read from
a supplied file descriptor; no credential values are printed.
"""
import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import time

PROJECT='5518c07b-e1c9-4876-ae5c-89ac304ca476'
ENVIRONMENT='d88245f4-e0cc-4040-83ea-4ea6406ff50b'
WEB='f5691230-a590-4b31-aa3a-374a4d10633c'
DB='83038144-9a2f-47f7-9644-7346cea62ea6'
VOLUME='47a0f73c-dd74-48fa-ad5c-c04c4a37b5a3'
PG_DEPLOYMENT='96fa6982-7535-4382-b415-0e96e985527c'
WEB_DEPLOYMENT='71b4b187-cd49-47ff-b66d-9b148ff55925'
DOMAIN='lajur-beta-lajur-pg187-build-qa.up.railway.app'


def validate_status(status,host):
    observed=status.get('observedAt') if isinstance(status,dict) else None
    if not isinstance(observed,(int,float)) or not 0 <= time.time()-observed <= 30:
        raise ValueError('Status Railway tidak cukup baru')
    if not isinstance(status,dict) or status.get('project',{}).get('id')!=PROJECT:
        raise ValueError('Project tidak sesuai')
    env=status.get('environment',{})
    if env.get('id')!=ENVIRONMENT or env.get('name')!='accounting':
        raise ValueError('Environment tidak sesuai')
    if 'stagedChanges' not in env or env['stagedChanges'] is not None or status.get('pendingWork')!=[]:
        raise ValueError('Ada perubahan tertunda atau status tidak lengkap')
    services=status.get('services')
    if not isinstance(services,list) or len(services)!=2:
        raise ValueError('Layanan tidak sesuai')
    by_id={s.get('id'):s for s in services}
    if set(by_id)!={WEB,DB} or by_id[WEB].get('name')!='lajur-beta' or by_id[DB].get('name')!='lajur-postgres-beta':
        raise ValueError('Layanan tidak sesuai')
    for sid,deployment in ((WEB,WEB_DEPLOYMENT),(DB,PG_DEPLOYMENT)):
        d=by_id[sid].get('latestDeployment') or {}
        if d.get('id')!=deployment or d.get('status')!='SUCCESS':
            raise ValueError('Deployment berubah')
    if by_id[DB].get('privateDomain')!=host:
        raise ValueError('Hostname privat tidak terverifikasi')
    vols=by_id[DB].get('volumes')
    if not isinstance(vols,list) or len(vols)!=1 or vols[0].get('id')!=VOLUME or vols[0].get('mountPath')!='/var/lib/postgresql':
        raise ValueError('Volume tidak sesuai')
    if by_id[WEB].get('volumes')!=[]:
        raise ValueError('Volume web tidak sesuai')


def generate_tls(host, run=subprocess.run):
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.railway\\.internal',host):
        raise ValueError('Hostname privat tidak sesuai')
    def call(args, data=None):
        result=run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=False,timeout=25)
        if result.returncode or not result.stdout: raise ValueError('Sertifikat tidak dapat dibuat')
        return result.stdout
    key=call(['/usr/bin/openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048'])
    cert=call(['/usr/bin/openssl','req','-new','-x509','-key','/dev/stdin','-days','365',
        '-subj','/CN='+host,'-addext','basicConstraints=critical,CA:TRUE',
        '-addext','extendedKeyUsage=serverAuth','-addext','subjectAltName=DNS:'+host],key)
    return key.decode('ascii'),cert.decode('ascii')


def create_patch(host,cert,key,tester_a,tester_b):
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.railway\\.internal',host):
        raise ValueError('Hostname privat tidak sesuai')
    for value in (tester_a,tester_b):
        if not isinstance(value,str) or not 16<=len(value)<=256 or any(c in value for c in '\\x00\\r\\n'):
            raise ValueError('Kata sandi penguji tidak sesuai')
    if tester_a==tester_b: raise ValueError('Kata sandi penguji harus berbeda')
    if 'PRIVATE KEY' not in key or 'BEGIN CERTIFICATE' not in cert:
        raise ValueError('Sertifikat tidak sesuai')
    identity,a,b,csrf=[secrets.token_urlsafe(32) for _ in range(4)]
    def sealed(value): return {'value':value,'isSealed':True}
    dbvars={
        'LAJUR_PG_MODE':{'value':'private-tls'},
        'LAJUR_PILOT_ACTION':{'value':'install-synthetic'},
        'LAJUR_PG_CERT_PEM':{'value':cert},
        'LAJUR_PG_CA_PEM':{'value':cert},
        'LAJUR_PG_KEY_PEM':sealed(key),
        'LAJUR_PILOT_IDENTITY_PASSWORD':sealed(identity),
        'LAJUR_PILOT_A_ROLE_PASSWORD':sealed(a),
        'LAJUR_PILOT_B_ROLE_PASSWORD':sealed(b),
        'LAJUR_PILOT_A_LOGIN_PASSWORD':sealed(tester_a),
        'LAJUR_PILOT_B_LOGIN_PASSWORD':sealed(tester_b),
    }
    webvars={
        'LAJUR_PUBLIC_HOST':{'value':DOMAIN},'LAJUR_DB_HOST':{'value':host},
        'LAJUR_DB_NAME':{'value':'postgres'},'LAJUR_DB_USER':{'value':'lajur_pilot_identity'},
        'LAJUR_DB_SERVICE_ID':{'value':DB},'LAJUR_POSTING_ENABLED':{'value':'1'},
        'LAJUR_DB_CA_PEM':{'value':cert},'LAJUR_CSRF_SECRET':sealed(csrf),
        'LAJUR_DB_PASSWORD':sealed(identity),
        'LAJUR_ROLE_PASSWORDS_JSON':sealed(json.dumps({'lajur_pilot_a':a,'lajur_pilot_b':b},separators=(',',':'))),
    }
    return {'services':{DB:{'variables':dbvars},WEB:{'variables':webvars}}}


def stage(status,host,tester_a,tester_b,*,run=subprocess.run):
    # status must be a fresh trusted Railway get-status result supplied by
    # the orchestrator, never a hand-authored document. The CLI itself does
    # not provide a compare-and-swap, so a final pending-work readback remains
    # mandatory before any operator approves deployment.
    validate_status(status,host)
    key,cert=generate_tls(host,run=run)
    payload=create_patch(host,cert,key,tester_a,tester_b)
    cmd=['railway','environment','edit','--project',PROJECT,'--environment',ENVIRONMENT,'--stage','--json']
    result=run(cmd,input=json.dumps(payload).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
               check=False,timeout=60)
    if result.returncode:
        raise RuntimeError('Railway tidak menerima perubahan tersegel')
    try: response=json.loads(result.stdout)
    except (ValueError,UnicodeError): raise RuntimeError('Respons Railway tidak dapat diverifikasi') from None
    if response.get('staged') is not True or response.get('committed') is True:
        raise RuntimeError('Status staging Railway tidak dapat diverifikasi')
    return True


def read_fd(fd):
    with os.fdopen(os.dup(fd),'r',encoding='utf-8') as handle:
        value=handle.read(65537)
    if len(value)>65536: raise ValueError('Input terlalu besar')
    return json.loads(value)


def main():
    parser=argparse.ArgumentParser(description='Stage variabel Lajur; tidak melakukan deploy.')
    parser.add_argument('--status-fd',type=int,required=True,help='FD status Railway tepercaya yang baru dibaca')
    parser.add_argument('--testers-fd',type=int,required=True,help='FD JSON berisi a dan b dari penyimpan rahasia')
    parser.add_argument('--private-host',required=True)
    args=parser.parse_args()
    status=read_fd(args.status_fd)
    testers=read_fd(args.testers_fd)
    if not isinstance(testers,dict) or set(testers)!={'a','b'}: raise ValueError('Input penguji tidak sesuai')
    if stage(status,args.private_host,testers['a'],testers['b']):
        print('Variabel disiapkan untuk review; belum diterapkan.')


if __name__=='__main__':
    try: main()
    except Exception:
        print('Persiapan ditahan; status, sumber rahasia, atau akses Railway perlu diperiksa.',file=sys.stderr)
        raise SystemExit(1) from None
