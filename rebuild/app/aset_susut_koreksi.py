"""Terminal full reversal contract. No free date, replacement or resume switch."""
from uuid import UUID
from psycopg.types.json import Jsonb
from . import aset_susut_posting as posting
Invalid=posting.Invalid
FIELDS=('scope','konfirmasi','referensi','alasan')
def preview(c,asset,source,data):
 return c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_koreksi_susut_kandidat(%s,%s,%s)s)x",(asset,source,Jsonb(data))).fetchone()
def store(c,asset,source,v,data):return c.execute('SELECT lajur.balik_susut_fixture(%s,%s,%s,%s,%s,%s)',(asset,source,UUID(v['event']),UUID(v['permintaan']),Jsonb(data),v['fingerprint'])).fetchone()[0]
def parse(form):
 pairs=list(form.multi_items());v=dict(pairs)
 if len(v)!=len(pairs)or set(v)!=set(('csrf','company','event','permintaan','fingerprint','tahap',*FIELDS))or any(not isinstance(x,str)or len(x)>300 for x in v.values()):raise Invalid('Field koreksi tidak sesuai.')
 try:
  for name in('company','event','permintaan'):v[name]=str(UUID(v[name]))
 except ValueError:raise Invalid('Identitas koreksi tidak sah.')from None
 return v,{k:v[k]for k in FIELDS}
def apply_reversals(c,asset,result):
 rows=[r[0]for r in c.execute('SELECT to_jsonb(r)FROM lajur.koreksi_susut_kandidat r WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND aset_id=%s ORDER BY waktu,id',(asset,))]
 originals={x['id']:x for x in result['actual']['rows']}
 reversed_total=0;valid=True
 for r in rows:
  e=r['snapshot']['entry'];profile=e['snapshot']['binding']['profil'];ident=UUID(r['id'])
  header=c.execute('SELECT to_jsonb(j),(SELECT to_jsonb(ap)FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id))FROM lajur.jurnal j WHERE j.id=%s',(ident,)).fetchone()
  j,ap=header if header else(None,None);lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
  ok=bool(j and ap and originals.get(r['asal_id'])==e and r['perusahaan_id']==e['perusahaan_id']and r['aset_id']==str(asset)and r['asal_id']==e['id']and r['jumlah']==e['jumlah']and r['tanggal']==e['tanggal']and j['perusahaan_id']==r['perusahaan_id']and j['id']==r['jurnal_id']==r['id']and j['tanggal']==r['tanggal']and j['permintaan_id']==r['permintaan_id']and j['diposting_oleh']==r['pengguna_id']and j['draf_id']==r['id']and j['revisi_draf']==1 and ap['pengguna_id']==r['pengguna_id']and ap['perusahaan_id']==r['perusahaan_id']and ap['jurnal_id']==r['id']and len(lines)==2 and sorted(lines)==sorted([(profile['akun_beban'],0,r['jumlah']),(profile['akun_akumulasi'],r['jumlah'],0)]))
  r['verified']=ok;valid=valid and ok;reversed_total+=r['jumlah']
 result['corrections']=rows;result['original_total']=result['actual']['total'];result['reversed_total']=reversed_total
 result['actual']['total']-=reversed_total;result['needs_plan_review']=bool(rows)
 result['clean']=result['clean']and valid and result['actual']['total']>=0
 result['gl_total']=result['actual']['total']if result['clean']else None
 result['nilai_buku_aktual']=result['state']['plan']['basis']-result['actual']['total']if result['state']['plan']and result['clean']else None
 return result
