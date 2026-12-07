"""Full0060 disposable schema must hold new posting, without fake Finance/source."""
from susut_koreksi_fixture import *
from full71_probe import install_full,install_candidate
with cluster()as connect:
    install_full(connect);order,asset=install_candidate(connect,accepted=False)
    with connect(autocommit=True)as c:
        c.execute('SET ROLE lajur_pilot_owner');c.execute((Path(__file__).parent/'candidate/aset_susut.sql').read_text());c.execute('RESET ROLE')
        for role in(A,B):
            c.execute('GRANT SELECT ON lajur.rencana_susut_aset_kandidat,lajur.audit_rencana_susut_kandidat,lajur.periode TO '+role)
            c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)TO '+role)
    install_posting(connect,owner='lajur_pilot_owner',roles=(A,B));install_correction(connect,owner='lajur_pilot_owner',roles=(A,B));before=ledger_fingerprint(connect)
    with connect(A)as c:
        assert aset_susut_gate.ready(c)and not post_gate.ready(c)
        print('FULL0060_PLAN_METADATA_TRUE_POSTING_GATE_FALSE true',flush=True)
    try:book_post(connect,asset,fp='0'*64)
    except psycopg.Error as exc:
        assert exc.sqlstate=='P0003'and'Adapter sumber/penomoran'in str(exc)
        print('FULL0060_DIRECT_SQL_POSTING_HELD',exc.sqlstate,flush=True)
    else:raise AssertionError('Full ledger posting guard failed')
    try:reverse(connect,asset,uuid4(),fp='0'*64)
    except psycopg.Error as exc:
        assert exc.sqlstate=='P0003'and'Adapter pembalik/penomoran'in str(exc)
        print('FULL0060_REVERSAL_HELD_P0003 true',flush=True)
    else:raise AssertionError('Reversal full ledger guard failed')
    with environment_correction(connect),TestClient(app_posting(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)as client:
        assert client.get('/aset-tetap/'+str(asset)+'/posting-buku-fixture',headers=headers()).status_code==503
        print('FULL0060_HTTP_POSTING_GATE503 true',flush=True)
    with connect(A)as c:
        for name in('koreksi_susut_kandidat','entry_susut_kandidat','review_susut_posting_kandidat','rencana_susut_aset_kandidat'):
            assert c.execute('SELECT count(*)FROM lajur.'+name).fetchone()==(0,)
    assert ledger_fingerprint(connect)==before
    print('FULL0060_NO_ENTRY_REVIEW_PLAN_OR_GL_MUTATION true',flush=True)
