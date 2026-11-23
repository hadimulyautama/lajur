"""Generate only fictional examples inside the ephemeral beta snapshot."""
from datetime import date
import secrets
from lajur.db import now, uid
from lajur.security import create_user
from lajur import trade

def populate(conn):
    today = date.today().isoformat()
    owner_id = create_user(conn, 'internal@example.invalid', 'Pemilik Contoh', secrets.token_urlsafe(32), 'owner')
    owner = conn.execute('SELECT * FROM users WHERE id=?', (owner_id,)).fetchone()
    for code, name, kind, role in (
        ('1100', 'Bank Contoh', 'asset', 'bank'),
        ('1200', 'Piutang Contoh', 'asset', 'receivable'),
        ('2100', 'Utang Contoh', 'liability', 'payable'),
        ('4100', 'Pendapatan Contoh', 'revenue', 'revenue'),
        ('6100', 'Beban Contoh', 'expense', 'expense'),
    ):
        conn.execute('INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)', (role,code,name,kind,role,now()))
    for ident, code, name, kind in (('example-customer','C-01','Pelanggan Contoh','customer'),('example-vendor','V-01','Pemasok Contoh','vendor')):
        conn.execute('INSERT INTO contacts VALUES(?,?,?,?,?,?,?)', (ident,code,name,kind,'','',now()))
    conn.execute('INSERT INTO products VALUES(?,?,?,?,?,0,?,?)',('example-service','J-01','Jasa Contoh','jasa',15000000,'revenue',now()))
    for side, contact, amount, account in (('sale','example-customer','150000','revenue'),('purchase','example-vendor','50000','expense')):
        trade.create_invoice(conn, owner, {'side':side,'date':today,'due_date':today,'contact_id':contact,'description':'Transaksi fiktif '+side,'lines':[{'product_id':'example-service','quantity':'1','price':amount,'account_id':account}]}, 'example-'+side+'-0001')
