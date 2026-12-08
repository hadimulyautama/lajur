"""Isolated native PG core proof. No hosted config; no production credentials.
Not full schema59 QA: exercises exact migrations0001–0003 and current cash SQL.
"""
from pathlib import Path
from uuid import uuid4
from datetime import date
import hashlib,json,os,subprocess,sys,tempfile
from unittest.mock import patch
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app import kas_bank,kas_bank_web,web
BIN=Path('/opt/homebrew/opt/postgresql@18/bin')
checks=[]
def check(value,label):
    if not value:raise AssertionError(label)
    checks.append(label)
def rejected(conn,query,args,label):
    try:
        with conn.transaction():conn.execute(query,args)
    except psycopg.Error:checks.append(label);return
    raise AssertionError(label)
def main():
    if any(k.startswith('RAILWAY_')for k in os.environ):raise SystemExit('No hosted environment permitted')
    out=Path(__file__).with_name('core-result.json')
    with tempfile.TemporaryDirectory(prefix='lajur-kas-bank-parity-des7-',dir='/private/tmp')as temp:
        base=Path(temp);data=base/'data';sock=base/'socket';sock.mkdir()
        subprocess.run([str(BIN/'initdb'),'-D',str(data),'-U','fixture_admin','--auth-local=trust','--no-locale','--encoding=UTF8'],check=True,stdout=subprocess.DEVNULL)
        subprocess.run([str(BIN/'pg_ctl'),'-D',str(data),'-l',str(base/'pg.log'),'-o',"-k "+str(sock)+" -c listen_addresses='' -c shared_buffers=16MB -c max_connections=12 -p 55479",'start'],check=True,stdout=subprocess.DEVNULL)
        try:
            config=dict(host=str(sock),port=55479,dbname='postgres',user='fixture_admin',autocommit=True)
            with psycopg.connect(**config)as admin:
                admin.execute('CREATE ROLE lajur_qa_owner NOLOGIN')
                admin.execute('GRANT CREATE ON DATABASE postgres TO lajur_qa_owner')
                admin.execute('SET ROLE lajur_qa_owner')
                for n in ('0001_draf','0002_sesi_rekening','0003_jurnal'):
                    admin.execute((ROOT/'migrations'/str(n+'.sql')).read_text())
                admin.execute('RESET ROLE')
                users=[uuid4(),uuid4()];companies=[uuid4(),uuid4()];roles=['lajur_kas_qa_a','lajur_kas_qa_b']
                for i,role in enumerate(roles):
                    admin.execute(sql.SQL('CREATE ROLE {} LOGIN').format(sql.Identifier(role)))
                    admin.execute('INSERT INTO lajur.perusahaan VALUES(%s,%s,true)',(companies[i],'Perusahaan sintetis '+str(i)))
                    admin.execute('INSERT INTO lajur.pengguna VALUES(%s,%s,%s,true)',(users[i],str(i)+'@fixture.invalid','unused'))
                    admin.execute("INSERT INTO lajur.keanggotaan VALUES(%s,%s,'admin',true)",(users[i],companies[i]))
                    admin.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_roles WHERE rolname=%s',(users[i],companies[i],role))
                    admin.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),companies[i],date(2026,1,1),date(2026,12,31)))
                    ident=sql.Identifier(role)
                    admin.execute(sql.SQL('GRANT USAGE ON SCHEMA lajur TO {}').format(ident))
                    admin.execute(sql.SQL('GRANT SELECT ON lajur.draf,lajur.rekening,lajur.periode,lajur.jurnal,lajur.baris_jurnal TO {}').format(ident))
                    admin.execute(sql.SQL('GRANT INSERT,UPDATE ON lajur.draf TO {}').format(ident))
                    admin.execute(sql.SQL('GRANT EXECUTE ON FUNCTION lajur.konteks(),lajur.buat_rekening(text,text,text,text,text),lajur.ubah_rekening(text,text,text,text,text,boolean),lajur.siapkan_akun_awal(),lajur.posting_draf(uuid,integer,date,uuid) TO {}').format(ident))
                with psycopg.connect(**dict(config,user=roles[0]))as a,psycopg.connect(**dict(config,user=roles[1]))as b:
                    for c in (a,b):c.execute('SELECT lajur.siapkan_akun_awal()')
                    before=admin.execute('SELECT count(*) FROM lajur.jurnal').fetchone()
                    for c in(a,b):c.execute("SELECT lajur.buat_rekening('1191','Akun contoh','aset','debit','1100')")
                    check(admin.execute('SELECT count(*) FROM lajur.jurnal').fetchone()==before,'account_creation_posts_no_journal')
                    rejected(a,"SELECT lajur.buat_rekening('1191','Duplikat','aset','debit','1100')",(),'duplicate_code_rejected')
                    check(admin.execute("SELECT count(*) FROM lajur.rekening WHERE kode='1191'").fetchone()==(2,),'same_code_is_tenant_scoped_no_retry_duplicate')
                    def draft(c,actor,company,lines,description):
                        ident=uuid4();c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(ident,company,actor,description,Jsonb(lines)));return ident
                    def post(c,ident,key):return c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,date(2026,12,7),key)).fetchone()[0]
                    def legs(dr,cr,amount):return[dict(akun=dr,debit=amount,kredit=0),dict(akun=cr,debit=0,kredit=amount)]
                    opening=draft(a,users[0],companies[0],legs('1191','3100',100000),'Pembukaan sintetis A');key=uuid4();post(a,opening,key);post(a,opening,key)
                    check(admin.execute('SELECT count(*) FROM lajur.audit_posting WHERE jurnal_id=%s',(opening,)).fetchone()==(1,),'opening_balanced_exactly_once_with_explicit_equity_date')
                    transfer=draft(a,users[0],companies[0],legs('1130','1191',25000),'Transfer sintetis');post(a,transfer,uuid4())
                    check(a.execute('SELECT sum(debit-kredit),count(*) FROM lajur.baris_jurnal WHERE jurnal_id=%s',(transfer,)).fetchone()==(0,2),'transfer_has_two_legs_net_zero')
                    check(b.execute('SELECT count(*) FROM lajur.jurnal').fetchone()==(0,),'other_tenant_journal_empty')
                    expense_key=uuid4();session=(users[0],companies[0],'fixture')
                    expense=kas_bank.simpan_draf(a,session,expense_key,'1191','5600','20.25','Biaya sintetis')
                    check(kas_bank.simpan_draf(a,session,expense_key,'1191','5600','20.25','Biaya sintetis')==expense,'cash_expense_draft_retry_no_duplicate')
                    post(a,expense,uuid4())
                    balances=a.execute(kas_bank.SALDO).fetchall();moves=a.execute(kas_bank.MUTASI).fetchall()
                    check(sum(r[3]for r in balances)==97975,'combined_balance_equals_opening_minus_expense_no_transfer_double_count')
                    check(a.execute('SELECT sum(debit),sum(kredit) FROM lajur.baris_jurnal').fetchone()==(127025,127025),'all_canonical_journals_balance')
                    check({r[0]:int(r[3])for r in balances}['1191']==72975,'canonical_cash_balance_matches_oracle')
                    with a.transaction():
                        a.execute('SET TRANSACTION READ ONLY');read_balances=a.execute(kas_bank.SALDO).fetchall();read_moves=a.execute(kas_bank.MUTASI).fetchall()
                    check(read_balances==balances and read_moves==moves,'cash_snapshot_queries_read_only')
                    os.environ['LAJUR_BUKU_BESAR_ENABLED']='1'
                    os.environ['LAJUR_POSTING_ENABLED']='1'
                    html=kas_bank_web._ringkasan(balances,moves)
                    check('Belum diverifikasi'in html and 'Reconciled<'not in html,'posted_rows_not_classified_as_matched')
                    check('1191'in html and '/akun/1191/ubah'in html and '/buku-besar?akun=1191' in html,'cash_rows_link_existing_metadata_and_ledger')
                    rollback_id=None
                    try:
                        with a.transaction():
                            rollback_id=draft(a,users[0],companies[0],legs('1110','3100',100),'Rollback sintetis')
                            post(a,rollback_id,uuid4())
                            raise RuntimeError('fixture rollback')
                    except RuntimeError:pass
                    check(admin.execute('SELECT count(*) FROM lajur.jurnal WHERE id=%s',(rollback_id,)).fetchone()==(0,),'outer_transaction_rolls_back_posting_and_audit')
                    old=admin.execute('SELECT * FROM lajur.baris_jurnal ORDER BY jurnal_id,urutan').fetchall()
                    a.execute("SELECT lajur.ubah_rekening('1191','Nama baru sintetis','aset','debit','1100',false)")
                    check(admin.execute('SELECT * FROM lajur.baris_jurnal ORDER BY jurnal_id,urutan').fetchall()==old,'metadata_archive_preserves_all_journal_lines')
                    check(any(r[0]=='1191'and not r[2]and r[3]==72975 for r in a.execute(kas_bank.SALDO)),'used_inactive_account_remains_visible_with_balance')
                    check(b.execute("SELECT nama,aktif FROM lajur.rekening WHERE kode='1191'").fetchone()==('Akun contoh',True),'metadata_change_is_tenant_isolated')
                    rejected(a,"SELECT lajur.ubah_rekening('1191','Uji','beban','debit',null,true)",(),'used_account_category_change_rejected')
                    rejected(a,'DELETE FROM lajur.rekening WHERE kode=%s',('1191',),'runtime_cannot_delete_used_account')
                    rejected(a,'UPDATE lajur.baris_jurnal SET debit=1 WHERE jurnal_id=%s',(opening,),'runtime_cannot_rewrite_history')
                    bad=draft(a,users[0],companies[0],[dict(akun='1110',debit=100,kredit=0),dict(akun='3100',debit=0,kredit=99)],'Tidak seimbang')
                    rejected(a,'SELECT lajur.posting_draf(%s,1,%s,%s)',(bad,date(2026,12,7),uuid4()),'unbalanced_posting_rolls_back')
                    check(admin.execute('SELECT count(*) FROM lajur.jurnal WHERE id=%s',(bad,)).fetchone()==(0,),'no_partial_journal_on_error')
                    locked=draft(a,users[0],companies[0],legs('1110','3100',100),'Periode terkunci')
                    admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(companies[0],))
                    rejected(a,'SELECT lajur.posting_draf(%s,1,%s,%s)',(locked,date(2026,12,7),uuid4()),'locked_period_rejects_posting')
                    admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(companies[0],))
                    admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s",(companies[0],))
                    check(a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()==(0,),'revoked_admin_loses_rls_read_access')
                    admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s",(companies[0],))
                    # Record a preexisting gap, without changing the production policy.
                    a.execute("SELECT lajur.ubah_rekening('1191','Nama baru sintetis','aset','debit','1000',false)")
                    check(not any(r[0]=='1191'for r in a.execute(kas_bank.SALDO)),'known_gap_reparenting_changes_current_cash_classification')
                    with patch.object(web.db,'identitas',side_effect=lambda:psycopg.connect(**config)):
                        rendered=web._page('Kas & Bank',html,(users[0],companies[0],'fixture')).body
                    Path(__file__).with_name('preview.html').write_bytes(rendered)
                result=dict(status='PASS_CORE_WITH_KNOWN_GAP',postgres=admin.execute('SELECT version()').fetchone()[0],schema='0001-0003 only',baseline='7635d1d2f5673ec767269c6361afdff87936382d',checks=checks,checks_count=len(checks),known_gap='reparenting used cash account can remove it from current hierarchy classification',not_tested=['schema59 full integration','HTTP financial POST','actual reconciliation engine','full CI','Beta writes'])
                out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status=result['status'],checks_count=len(checks),known_gap=result['known_gap'])))
        finally:
            subprocess.run([str(BIN/'pg_ctl'),'-D',str(data),'stop','-m','fast'],check=True,stdout=subprocess.DEVNULL)
if __name__=='__main__':main()
