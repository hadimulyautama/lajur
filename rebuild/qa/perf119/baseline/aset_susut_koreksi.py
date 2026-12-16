"""Terminal full reversal contract. No free date, replacement or resume switch."""
from . import aset_adapter62 as release62
from uuid import UUID
from psycopg.types.json import Jsonb
from . import aset_susut_posting as posting
Invalid=posting.Invalid
FIELDS=('scope','konfirmasi','referensi','alasan')
def preview(c,asset,source,data):
 return c.execute(release62.sql(c,"SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_koreksi_susut_kandidat(%s,%s,%s)s)x"),(asset,source,Jsonb(data))).fetchone()
def store(c,asset,source,v,data):return c.execute(release62.sql(c,'SELECT lajur.balik_susut_fixture(%s,%s,%s,%s,%s,%s)'),(asset,source,UUID(v['event']),UUID(v['permintaan']),Jsonb(data),v['fingerprint'])).fetchone()[0]
def parse(form):
 pairs=list(form.multi_items());v=dict(pairs)
 if len(v)!=len(pairs)or set(v)!=set(('csrf','company','event','permintaan','fingerprint','tahap',*FIELDS))or any(not isinstance(x,str)or len(x)>300 for x in v.values()):raise Invalid('Field koreksi tidak sesuai.')
 try:
  for name in('company','event','permintaan'):v[name]=str(UUID(v[name]))
 except ValueError:raise Invalid('Identitas koreksi tidak sah.')from None
 if not release62.token(v['scope'],'balik_penuh','balik_penuh_fixture')or not release62.token(v['konfirmasi'],'ditinjau','ditinjau_fixture'):raise Invalid('Pembalik penuh memerlukan konfirmasi eksplisit; rencana pengganti belum tersedia.')
 return v,{k:v[k]for k in FIELDS}
def apply_reversals(c,asset,result):
 rows=[r[0]for r in c.execute('SELECT to_jsonb(r)FROM lajur.koreksi_susut_kandidat r WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND aset_id=%s ORDER BY waktu,id',(asset,))]
 originals={x['id']:x for x in result['actual']['rows']}
 formal=release62.formal(c);reversed_total=0;valid=True
 for r in rows:
  e=r['snapshot']['entry'];profile=e['snapshot']['binding']['profil'];ident=UUID(r['id'])
  j,proof=posting._read_header_proof(c,ident,formal)
  lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
  source_ok=posting._same_header(j,r)and(posting._number_matches(proof,r,'SUSUT','balik',e['jurnal_id'])if formal else posting._audit_matches(proof,r))
  ok=bool(source_ok and originals.get(r['asal_id'])==e and r['perusahaan_id']==e['perusahaan_id']and r['aset_id']==str(asset)and r['asal_id']==e['id']and r['jumlah']==e['jumlah']and r['tanggal']==e['tanggal']and len(lines)==2 and sorted(lines)==sorted([(profile['akun_beban'],0,r['jumlah']),(profile['akun_akumulasi'],r['jumlah'],0)]))
  if formal:r['header_sumber_sesuai']=source_ok
  r['verified']=ok;valid=valid and ok;reversed_total+=r['jumlah']
 result['corrections']=rows;result['original_total']=result['actual']['total'];result['reversed_total']=reversed_total
 result['actual']['total']-=reversed_total;result['needs_plan_review']=bool(rows)
 result['clean']=result['clean']and valid and result['actual']['total']>=0
 result['gl_total']=result['actual']['total']if result['clean']else None
 result['nilai_buku_aktual']=result['state']['plan']['basis']-result['actual']['total']if result['state']['plan']and result['clean']else None
 return result
