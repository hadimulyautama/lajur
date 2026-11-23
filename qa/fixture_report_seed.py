"""Generate two synthetic tenant examples only in the ephemeral QA cluster."""
def populate_report(admin,company_a,company_b):
    if admin.execute("SELECT current_database(),session_user,inet_server_addr() IS NULL").fetchone()!=('lajur_draft_fixture','lajur_fixture_admin',True):
        raise ValueError('fixture unavailable')
    for company,amount in ((company_a,125000),(company_b,250000)):
        for identity,code,name,kind in (('shared-cash','101','Kas Contoh','asset'),('shared-expense','501','Beban Contoh','expense')):
            admin.execute('INSERT INTO ledger.accounts(company_id,id,code,name,kind,created_at) VALUES(%s,%s,%s,%s,%s,%s)',(company,identity,code,name,kind,'fixture'))
        for identity,state in (('shared-posted','posted'),('shared-draft','draft')):
            admin.execute('INSERT INTO ledger.journal_entries(company_id,id,effective_date,state) VALUES(%s,%s,%s,%s)',(company,identity,'2026-01-02',state))
            for suffix,account,debit,credit in (('d','shared-expense',amount,0),('c','shared-cash',0,amount)):
                admin.execute('INSERT INTO ledger.journal_lines(company_id,id,entry_id,account_id,debit_minor,credit_minor) VALUES(%s,%s,%s,%s,%s,%s)',(company,identity+suffix,identity,account,debit,credit))
