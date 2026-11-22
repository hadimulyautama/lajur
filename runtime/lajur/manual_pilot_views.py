"""Narrow manual-journal pilot pages; callable only in bound server scope."""
from . import accounting as ac,document_snapshots,views
from .security import AccessDenied
from .standalone_bridge_context import current

def _bound(conn):
 if current(conn) is None:raise AccessDenied('Akses perusahaan tidak tersedia.')

def listing(conn):
 _bound(conn)
 rows=conn.execute("SELECT id,number,effective_date,description,total_minor,status FROM documents WHERE kind='manual' ORDER BY effective_date DESC,created_at DESC,number DESC LIMIT 50").fetchall()
 result=views.page_heading('JURNAL UMUM','Jurnal umum','Menampilkan maksimal 50 jurnal terbaru.',views.link('/documents/new?kind=manual','+ Buat jurnal','button primary'))
 result+='<section class="panel"><table><thead><tr><th>Nomor</th><th>Tanggal</th><th>Keterangan</th><th>Jumlah</th><th>Status</th></tr></thead><tbody>'
 for row in rows:
  result+='<tr><td>'+views.link('/documents/'+str(row['id']),str(row['number']))+'</td><td>'+views.h(row['effective_date'])+'</td><td>'+views.h(row['description'])+'</td><td>'+views.h(ac.amount_display(row['total_minor']))+'</td><td>'+views.h(row['status'])+'</td></tr>'
 return result+'</tbody></table></section>'

def detail(conn,doc_id):
 _bound(conn)
 row=conn.execute("SELECT id,number,effective_date,description,total_minor,status,created_at FROM documents WHERE id=? AND kind='manual'",(doc_id,)).fetchone()
 if not row:raise LookupError()
 identity=document_snapshots.identity_for(conn,'financial',doc_id)
 lines=conn.execute("SELECT a.code,a.name,l.debit_minor,l.credit_minor,l.description FROM journal_entries e JOIN journal_lines l ON l.entry_id=e.id JOIN accounts a ON a.id=l.account_id WHERE e.document_id=? AND e.state='posted' ORDER BY l.rowid",(doc_id,)).fetchall()
 if len(lines)<2:raise ac.ValidationError('Jurnal tidak tersedia.')
 result=views.page_heading('JURNAL UMUM',str(row['number']),str(row['description']),views.link('/documents?kind=manual','← Kembali ke jurnal','button secondary'))
 result+='<section class="panel"><p>Perusahaan saat dokumen dibuat: '+views.h(identity['company']['name'])+'</p><p>Tanggal: '+views.h(row['effective_date'])+'</p><table><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th><th>Keterangan</th></tr></thead><tbody>'
 for line in lines:
  result+='<tr><td>'+views.h(line['code'])+' — '+views.h(line['name'])+'</td><td>'+views.h(ac.amount_display(line['debit_minor']))+'</td><td>'+views.h(ac.amount_display(line['credit_minor']))+'</td><td>'+views.h(line['description'])+'</td></tr>'
 return result+'</tbody></table><p>Jumlah: '+views.h(ac.amount_display(row['total_minor']))+'</p></section>'
