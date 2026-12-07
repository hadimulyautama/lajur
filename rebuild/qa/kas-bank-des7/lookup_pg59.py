"""Deterministic lookup paging fixture; no ledger or source-history mutation."""
from http_fixture import factory,socket
from http_pg59 import Inputs
from matching_pg59 import uid
from reader_pg59 import all_old
from pg59_fixture import OUT,connect
from fastapi.testclient import TestClient
from app import web,rekonsiliasi_bank_api as api
import json,secrets
checks=[]
def ok(value,label):
 if not value:raise AssertionError(label)
 checks.append(label)
def main():
 if (OUT/'lookup-result.json').exists():raise RuntimeError('Proof exists; inspect before repeating')
 app=factory();base='https://kas-bank-fixture.up.railway.app';url='/kas-bank/1130/rekonsiliasi'
 with connect()as admin:
  actor,company=admin.execute("SELECT pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a'").fetchone();token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36)
  admin.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '1hour')",(web._hash(token),actor,company,web._hash(csrf)))
  before=all_old(admin);(OUT/'lookup-intent.json').write_text(json.dumps(dict(scope='22 deterministic manual rows A only',key_prefix='lookup-page-')))
  with socket('lajur_pilot_a')as a:
   for n in range(22):
    key=uid('lookup-page-'+str(n));old=admin.execute('SELECT hasil FROM lajur.kas_bank_permintaan WHERE perusahaan_id=%s AND kunci=%s',(company,key)).fetchone();revision=old[0]['revisi']-1 if old else a.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
    api.write(a,'manual',key,revision,dict(akun='1130',tanggal='2026-12-07',jumlah_minor=100+n,referensi='LOOKUP-A-'+str(n),deskripsi='Bukti sintetis halaman '+str(n),konfirmasi_sumber='rekening_koran_bank'));a.commit()
  c=TestClient(app,base_url=base,follow_redirects=False);c.cookies.set('lajur_session',token);c.cookies.set('lajur_csrf',csrf)
  p1=c.get(url+'/pilihan?page=1').json();p2=c.get(url+'/pilihan?page=2').json()
  ok(len(p1['rows'])<=20 and p1['more'],'lookup_server_20_with_more')
  ok(bool(p2['rows'])and not({r['value']for r in p1['rows']}&{r['value']for r in p2['rows']}),'older_page_disjoint_ids')
  ok(c.get(url+'/pilihan?sisi=evil').status_code==422,'invalid_lookup_side_rejected')
  ok(c.get(url+'/pilihan?page=0').status_code==422,'invalid_lookup_page_rejected')
  r=c.get(url+'/pilihan');ok(r.headers.get('cache-control')=='no-store','lookup_private_no_store')
  ok(c.get(url+'?history_page=2').status_code==200,'history_page_two_supported')
  page=c.get(url).text;ok('data-choice="bank"'in page and 'data-choice="jurnal"'in page and 'cloneNode(true)'in page,'native_choice_pagers_keep_selected_option')
  ok(before==all_old(admin),'lookup_seed_no_old_facts_or_sequences_changed')
  (OUT/'browser-page.html').write_text(page)
  (OUT/'lookup-result.json').write_text(json.dumps(dict(status='PASS_LOOKUP_PAGING',checks=len(checks),details=checks),indent=2));print(json.dumps(dict(status='PASS_LOOKUP_PAGING',checks=len(checks))))
if __name__=='__main__':main()
