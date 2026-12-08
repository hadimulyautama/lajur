"""Local full0060 plan compatibility without inventing a recognized source."""
from susut_fixture import *
from full71_probe import install_full,install_candidate
with cluster()as connect:
    install_full(connect);order,asset=install_candidate(connect,accepted=False)
    with connect(autocommit=True)as c:
        c.execute('SET ROLE lajur_pilot_owner');c.execute((Path(__file__).parent/'candidate/aset_susut.sql').read_text());c.execute('RESET ROLE')
        for role in(A,B):
            c.execute('GRANT SELECT ON lajur.rencana_susut_aset_kandidat,lajur.audit_rencana_susut_kandidat,lajur.periode TO '+role)
            c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)TO '+role)
    before=ledger_fingerprint(connect)
    with connect(A)as c:
        assert aset_susut_gate.ready(c)
        from app import aset_nonstok_gate
        assert not aset_nonstok_gate.ready(c)
        print('FULL0060_PLAN_OPERATIONAL_TRUE_FINANCIAL_FALSE true',flush=True)
    with environment_susut(connect),TestClient(app_susut(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)as client:
        page='/aset-tetap/'+str(asset)+'/penyusutan-buku'
        r=client.get(page,headers=headers());assert r.status_code==200 and 'Mulai ditahan'in r.text and 'Belum ditetapkan'in r.text
        assert client.post(page+'/aksi/mulai',headers=headers(),data=book_form(uuid4())).status_code==409
        print('FULL0060_HTTP_READ200_MISSING_RECOGNITION_HELD409 true',flush=True)
    with connect(A)as c:
        assert c.execute('SELECT count(*)FROM lajur.rencana_susut_aset_kandidat').fetchone()==(0,)
        assert c.execute('SELECT count(*)FROM lajur.audit_rencana_susut_kandidat').fetchone()==(0,)
        assert c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()==(None,)
    assert ledger_fingerprint(connect)==before
    print('FULL0060_NO_PLAN_AUDIT_ENTRY_GL_OR_LEGACY_DATE_MUTATION true',flush=True)
