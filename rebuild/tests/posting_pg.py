"""CI-only integration test against a disposable local PostgreSQL service."""
import os
from pathlib import Path
from uuid import uuid4
import sys

import psycopg
from psycopg.types.json import Jsonb

if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('LAJUR_CI_FIXTURE') != 'synthetic-only':
    raise SystemExit('CI fixture only')
CONFIG = dict(host='127.0.0.1', port=5432, dbname='postgres',
              user='postgres', password=os.environ.get('LAJUR_CI_PG_PASSWORD', ''), connect_timeout=3)
ROOT = Path(__file__).resolve().parents[1] / 'migrations'
sys.path.insert(0, str(ROOT.parent))
from app.migrasi import terapkan, terapkan_jurnal


def denied(connection, query, args=()):
    try:
        connection.execute(query, args)
    except psycopg.Error:
        return
    raise AssertionError('operation unexpectedly permitted')


def main():
    with psycopg.connect(**CONFIG, autocommit=True) as admin:
        identity = admin.execute("SELECT current_database(), current_user, current_setting('server_version_num')").fetchone()
        if identity != ('postgres', 'postgres', '180007'):
            raise ValueError('fixture target mismatch')
        for role in ('lajur_ci_owner','lajur_ci_a','lajur_ci_b','lajur_ci_viewer'):
            attrs = 'NOLOGIN' if role.endswith('owner') else "LOGIN PASSWORD 'ci-only-not-a-secret'"
            admin.execute('CREATE ROLE '+role+' '+attrs+' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        admin.execute('GRANT CREATE ON DATABASE postgres TO lajur_ci_owner')
        admin.execute('SET ROLE lajur_ci_owner')
        first, second, third = [(ROOT/name).read_bytes() for name in ('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
        assert terapkan(admin, first, second) is True
        assert terapkan(admin, first, second) is False
        assert terapkan_jurnal(admin, first, second, third) is True
        assert terapkan_jurnal(admin, first, second, third) is False
        try: terapkan_jurnal(admin, first, second, third+b'\\n-- changed')
        except ValueError: pass
        else: raise AssertionError('modified migration unexpectedly accepted')
        company_a, company_b, actor_a, actor_b, viewer = [uuid4() for _ in range(5)]
        admin.execute('INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,%s),(%s,%s)',
                      (company_a,'Contoh A',company_b,'Contoh B'))
        admin.execute('INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s)',
                      (actor_a,'a@fixture.invalid','fixture',actor_b,'b@fixture.invalid','fixture',viewer,'v@fixture.invalid','fixture'))
        admin.execute('INSERT INTO lajur.keanggotaan VALUES (%s,%s,%s,true),(%s,%s,%s,true),(%s,%s,%s,true)',
                      (actor_a,company_a,'admin',actor_b,company_b,'admin',viewer,company_a,'viewer'))
        for name, actor, company in (('lajur_ci_a',actor_a,company_a),('lajur_ci_b',actor_b,company_b),('lajur_ci_viewer',viewer,company_a)):
            admin.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s', (actor,company,name))
        admin.execute('GRANT USAGE ON SCHEMA lajur TO lajur_ci_a,lajur_ci_b,lajur_ci_viewer')
        admin.execute('GRANT EXECUTE ON FUNCTION lajur.konteks() TO lajur_ci_a,lajur_ci_b,lajur_ci_viewer')
        admin.execute('GRANT EXECUTE ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid) TO lajur_ci_a,lajur_ci_b,lajur_ci_viewer')
        admin.execute('GRANT SELECT ON lajur.draf,lajur.rekening,lajur.jurnal,lajur.baris_jurnal TO lajur_ci_a,lajur_ci_b,lajur_ci_viewer')
        admin.execute('GRANT INSERT ON lajur.draf TO lajur_ci_a,lajur_ci_b')
        admin.execute('GRANT UPDATE(keterangan,baris,diarsipkan_pada) ON lajur.draf TO lajur_ci_a,lajur_ci_b')
        admin.execute('RESET ROLE')
        admin.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s),(%s,%s,%s)',
                      (company_a,'100','Kas A',company_a,'500','Beban A',company_b,'100','Kas B',company_b,'500','Beban B'))
        admin.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir) VALUES (%s,%s,%s,%s),(%s,%s,%s,%s)',
                      (uuid4(),company_a,'2026-01-01','2026-12-31',uuid4(),company_b,'2026-01-01','2026-12-31'))
        print('STAGE fixture_accounts_ready', flush=True)

        creds = dict(CONFIG, user='lajur_ci_a', password='ci-only-not-a-secret')
        othercreds = dict(CONFIG, user='lajur_ci_b', password='ci-only-not-a-secret')
        viewercreds = dict(CONFIG, user='lajur_ci_viewer', password='ci-only-not-a-secret')
        with psycopg.connect(**creds, autocommit=True) as a, psycopg.connect(**othercreds, autocommit=True) as b, psycopg.connect(**viewercreds, autocommit=True) as v:
            draft, key = uuid4(), uuid4()
            lines = [{'akun':'100','debit':12500000,'kredit':0},
                     {'akun':'500','debit':0,'kredit':12500000}]
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)',
                      (draft,company_a,actor_a,'Biaya pengiriman — contoh',Jsonb(lines)))
            assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (0,)
            posted = a.execute('SELECT lajur.posting_draf(%s,%s,%s,%s)', (draft,1,'2026-11-24',key)).fetchone()
            assert posted == (draft,)
            assert a.execute('SELECT lajur.posting_draf(%s,%s,%s,%s)', (draft,1,'2026-11-24',key)).fetchone() == (draft,)
            assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (1,)
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(draft,1,'2026-11-25',key))
            denied(a,'UPDATE lajur.jurnal SET keterangan=%s WHERE id=%s',('ditolak',draft))
            denied(admin,'DELETE FROM lajur.baris_jurnal WHERE jurnal_id=%s',(draft,))
            assert a.execute('SELECT sum(debit),sum(kredit) FROM lajur.baris_jurnal').fetchone() == (12500000,12500000)
            assert a.execute('SELECT akun,sum(debit),sum(kredit) FROM lajur.baris_jurnal GROUP BY akun ORDER BY akun').fetchall() == [('100',12500000,0),('500',0,12500000)]
            assert b.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (0,)
            assert b.execute('SELECT count(*) FROM lajur.baris_jurnal').fetchone() == (0,)
            denied(b,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(draft,1,'2026-11-24',uuid4()))
            denied(v,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(draft,1,'2026-11-24',uuid4()))
            denied(a,'UPDATE lajur.draf SET keterangan=%s WHERE id=%s',('diubah',draft))
            denied(a,'INSERT INTO lajur.audit_posting(jurnal_id,perusahaan_id,pengguna_id) VALUES(%s,%s,%s)',(draft,company_a,actor_a))
            bad, badkey = uuid4(), uuid4()
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,%s,%s)',
                      (bad,company_a,actor_a,'Tidak seimbang',Jsonb([{'akun':'100','debit':500,'kredit':0},{'akun':'500','debit':0,'kredit':400}])))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(bad,1,'2026-11-24',badkey))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(bad,1,'2026-11-24',key))
            assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone() == (1,)
            closed = uuid4()
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,%s,%s)',
                      (closed,company_a,actor_a,'Periode tertutup',Jsonb(lines)))
            admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s', (company_a,))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(closed,1,'2026-11-24',uuid4()))
            admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s', (company_a,))
            assert a.execute('SELECT count(*) FROM lajur.jurnal WHERE draf_id=%s',(closed,)).fetchone() == (0,)
            admin.execute('SET ROLE lajur_ci_owner')
            admin.execute("CREATE FUNCTION lajur.fixture_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic failure'; END $$")
            admin.execute('CREATE TRIGGER fixture_audit_fail BEFORE INSERT ON lajur.audit_posting FOR EACH ROW EXECUTE FUNCTION lajur.fixture_audit_fail()')
            admin.execute('RESET ROLE')
            rollback_draft = uuid4()
            a.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,%s,%s)',
                      (rollback_draft,company_a,actor_a,'Uji batal',Jsonb(lines)))
            denied(a,'SELECT lajur.posting_draf(%s,%s,%s,%s)',(rollback_draft,1,'2026-11-24',uuid4()))
            assert a.execute('SELECT count(*) FROM lajur.jurnal WHERE draf_id=%s',(rollback_draft,)).fetchone() == (0,)
            assert admin.execute('SELECT count(*) FROM lajur.audit_posting').fetchone() == (1,)
    print('PASS scoped posting, balanced ledger, replay, isolation and audit rollback', flush=True)


if __name__ == '__main__':
    main()
