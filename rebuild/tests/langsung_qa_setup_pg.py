"""One-time synthetic browser fixtures with an explicit two-save all-cash budget."""
import json,os,pathlib
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real
from koreksi_dokumen_pg import DAY
from test_dokumen_biaya import item
from app import dokumen_biaya_koreksi as domain


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15440'
    state=json.loads(pathlib.Path('/private/tmp/lajur-direct-0017-current.json').read_text());folder=pathlib.Path(state['base']);path=folder/'qa-source.json'
    assert not path.exists(),'Inspect saved fixtures before repeating setup'
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        assert state['stage']=='0017-installed-synthetic'
        people=[fid('pemasok-a')]+[a.execute('SELECT id FROM lajur.kontak WHERE nama=%s',(f'Penerima sintetis0017 {i}',)).fetchone()[0] for i in (2,3)]
        version=a.execute("SELECT v.id FROM lajur.versi_pajak v JOIN lajur.pajak p ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id) WHERE p.nama='PPN0017 sintetis11'").fetchone()[0]
        a.execute("SELECT lajur.buat_rekening('Q17LONG',%s,'aset','debit','1100')",('Z'*40,))
        original=[item(people[0],jumlah='100000',akun_kas='1131',mode_pajak='belum_termasuk',versi_pajak=str(version),kredit_ppn='masukan'),item(people[1],jumlah='75000',akun_kas='1132',akun_beban='5500')]
        source=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'QA-DIRECT0017',%s)",(source,uuid4(),DAY,Jsonb(original)));journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(source,uuid4())).fetchone()[0]
        meta=domain.info(a,source);assert meta['boleh_ubah'] and meta['semua_langsung']
        result=dict(environment='synthetic-only localhost15440 PostgreSQL18.7',target_id=state['target_id'],primary=str(source),original_journal=str(journal),logical_number=meta['nomor_akar'],people=list(map(str,people)),tax_version=str(version),day=DAY.isoformat(),banks=['1131','1132'],long_bank='Q17LONG',initial_total_minor=18600000,budget='Exactly2 native Edit Saves onprimary/currentleaf:390 replace161k(A88800inclVATinput Bank1132recipientC expense5400;B50000Bank1131recipientB expense5500;newC20000exclVATexpense Bank1131recipientA expense5600), then1366 removefirst88.8kitem leaving2rows/72.2k. No PAY/REV/master writes. All otherbrowseractions Cancel/preview/search/add/remove/longmaxamount are readonly. Preserve originalrows and receipts beforeassertion.')
        path.write_text(json.dumps(result,indent=2));path.chmod(0o600)
        print(json.dumps(result),flush=True)

if __name__=='__main__':checks()
