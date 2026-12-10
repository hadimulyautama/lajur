"""Closed lot72 synthetic browser scope; no arbitrary business POST paths."""
import re
from scope71 import U
def allowed(path,method,scope_path=None):
 if method not in('GET','POST')or not path.startswith('/')or any(v in path for v in('%','#','?')):return False
 if path in('/login','/perusahaan'):return True
 prefix='/api/v1/inventory/lot-conversions/'
 if method=='POST':return path in tuple(prefix+x for x in('preview','apply','cancel'))
 return(path in('/draf','/jurnal-manual','/favicon.ico','/health','/manufaktur/konversi','/manufaktur/konversi/baru')
  or bool(re.fullmatch(r'/static/lajur/assets/[A-Za-z0-9_.-]+\.(?:js|css)',path))
  or bool(re.fullmatch(r'/manufaktur/konversi/(?:dokumen/)?'+U+r'(?:/(?:ubah|hapus))?',path))
  or path in tuple(prefix+x for x in('bootstrap','lots','warehouses','products','accounts','formulas','documents'))
  or bool(re.fullmatch(re.escape(prefix)+r'(?:formulas/'+U+r'|documents/'+U+r'(?:/(?:history|lots))?|requests/'+U+r')',path))
  or bool(re.fullmatch(r'/pembelian/(?:tagihan|penerimaan)/'+U,path))
  or bool(re.fullmatch(r'/persediaan/saldo-awal/'+U,path)))
