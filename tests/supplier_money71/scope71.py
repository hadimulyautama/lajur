"""Closed synthetic browser paths. No external origin or arbitrary business POST."""
import re
U=r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
def allowed(path,method,scope_path=None):
 if method not in('GET','POST')or not path.startswith('/')or any(x in path for x in ['%','#','?']):return False
 if path in ['/login','/perusahaan']:return True
 if method=='GET':
  return path in ['/jurnal-manual','/draf','/favicon.ico','/health','/pembelian/tagihan','/laporan/utang-pemasok']or bool(re.fullmatch(r'/static/lajur/assets/[A-Za-z0-9_.-]+\.(?:js|css)',path))or bool(re.fullmatch(r'/pembelian/penyelesaian/(?:uangsupplier(?:/baru/(?:advance_refund|batch_payment)|/dokumen/'+U+r'(?:/(?:ubah|hapus))?)?|tagihan|dokumen/'+U+r')',path))or bool(re.fullmatch(r'/api/v1/purchasing/supplier-money/(?:bootstrap|advances|invoices|suppliers|accounts|documents|documents/'+U+r'(?:/history)?|requests/'+U+r')',path))or bool(re.fullmatch(r'/api/v1/purchasing/settlements/(?:bootstrap|documents|documents/'+U+r'(?:/(?:history|payments))?)',path))or bool(re.fullmatch(r'/pembelian(?:-aset)?/dokumen/'+U,path))or bool(re.fullmatch(r'/jurnal/'+U,path))or bool(re.fullmatch(r'/pembelian/penyelesaian/dp/dokumen/'+U,path))or bool(re.fullmatch(r'/api/v1/purchasing/advances/(?:bootstrap|choices|documents/'+U+r'(?:/history)?|orders/'+U+r'(?:/(?:documents|invoices))?)',path))
 return bool(re.fullmatch(r'/api/v1/purchasing/supplier-money/(?:preview|commands|cancel-request)',path))
