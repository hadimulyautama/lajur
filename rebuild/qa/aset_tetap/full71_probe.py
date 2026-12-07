"""Disposable schema0060 compatibility probe, no hosted operator invocation."""
from register_fixture import *
from app.migrasi import terapkan,terapkan_jurnal


def install_full(connect):
    with connect(autocommit=True)as c:
        c.execute('CREATE ROLE postgres LOGIN SUPERUSER')
        c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION')
        c.execute('CREATE ROLE lajur_pilot_owner NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE')
        for role in (IDENTITY,A,B):c.execute('CREATE ROLE '+role+' LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE')
        c.execute('GRANT CREATE ON DATABASE postgres TO lajur_pilot_owner')
        c.execute('SET ROLE lajur_pilot_owner')
        sources=ROOT/'rebuild/migrations';raw=[(sources/name).read_bytes()for name in ('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
        terapkan(c,*raw[:2]);terapkan_jurnal(c,*raw)
        c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
        for tenant,actor,role in ((TA,UA,A),(TB,UB,B)):
            c.execute("INSERT INTO lajur.perusahaan(id,nama)VALUES(%s,'Full71 Synthetic')",(tenant,))
            c.execute("INSERT INTO lajur.pengguna(id,email,sandi_hash)VALUES(%s,%s,'synthetic')",(actor,str(actor)+'@example.test'))
            c.execute("INSERT INTO lajur.keanggotaan VALUES(%s,%s,'admin',true)",(actor,tenant))
            c.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_roles WHERE rolname=%s',(actor,tenant,role))
        c.execute('GRANT USAGE ON SCHEMA lajur TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b')
        c.execute('GRANT EXECUTE ON FUNCTION lajur.konteks()TO lajur_pilot_a,lajur_pilot_b')
        c.execute('GRANT SELECT ON lajur.draf,lajur.rekening,lajur.jurnal,lajur.baris_jurnal TO lajur_pilot_a,lajur_pilot_b')
        c.execute('GRANT EXECUTE ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid),lajur.buat_rekening(text,text,text,text,text),lajur.ubah_rekening(text,text,text,text,text,boolean),lajur.siapkan_akun_awal()TO lajur_pilot_a,lajur_pilot_b')
        c.execute('GRANT INSERT ON lajur.draf TO lajur_pilot_a,lajur_pilot_b')
        c.execute('GRANT UPDATE(keterangan,baris,diarsipkan_pada)ON lajur.draf TO lajur_pilot_a,lajur_pilot_b')
        c.execute('GRANT SELECT ON lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO lajur_pilot_identity')
        c.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON lajur.sesi,lajur.percobaan_login TO lajur_pilot_identity')
        for file in sorted(sources.glob('*.sql')):
            if not 4<=int(file.name[:4])<=60:continue
            print('APPLY_OWN_DISPOSABLE',file.name,flush=True)
            with c.transaction():
                c.execute('SET LOCAL ROLE lajur_pilot_owner')
                c.execute(file.read_text())
                c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(file.stem,hashlib.sha256(file.read_bytes()).hexdigest()))
        c.execute('RESET ROLE')
        print('FULL_SCHEMA',c.execute('SELECT count(*),max(versi)FROM lajur.migrasi_modul').fetchone(),flush=True)

def install_candidate(connect,*,accepted=True):
    from nonstok_fixture import acquisition,event_data,post_event,evidence_id
    from app import aset_request_gate,aset_register_gate,aset_nonstok_gate,aset_penerimaan_gate
    with connect(autocommit=True)as c:
        c.execute('SET ROLE lajur_pilot_owner')
        for name in ('aset_request','aset_register','aset_nonstok','aset_penerimaan','aset_penawaran'):
            c.execute((Path(__file__).parent/'candidate'/(name+'.sql')).read_text())
        c.execute('RESET ROLE')
        tables=('request_aset_kandidat','aset_register','audit_aset_register','profil_nonstok_kandidat','perolehan_nonstok_kandidat','event_nonstok_kandidat','bukti_penerimaan_aset_kandidat','audit_penerimaan_aset_kandidat','penawaran_aset_kandidat','audit_penawaran_aset_kandidat','asal_pesanan_aset_kandidat')
        signatures=('simpan_aset_register(uuid,integer,uuid,text,jsonb)','buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text)','saldo_nonstok_kandidat(uuid)','snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)','simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)','simpan_penerimaan_aset_kandidat(uuid,uuid,uuid,uuid,integer,text,jsonb)','simpan_penawaran_aset_kandidat(uuid,uuid,uuid,integer,text,jsonb)')
        for role in (A,B):
            c.execute('GRANT SELECT ON '+','.join('lajur.'+t for t in tables)+' TO '+role)
            for signature in signatures:c.execute('GRANT EXECUTE ON FUNCTION lajur.'+signature+' TO '+role)
        for tenant,supplier in ((TA,UUID(int=901)),(TB,UUID(int=902))):
            c.execute("INSERT INTO lajur.kontak VALUES(%s,%s,1,ARRAY['pemasok'],'Full71 Supplier','','','','','{}',NULL,true)",(tenant,supplier))
            c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),tenant,date(2026,1,1),date(2026,12,31)))
            for code,name,kind,normal,parent in [('1100','Bank','aset','debit',None),('1101','Synthetic Bank','aset','debit','1100'),('1400','Advance','aset','debit',None),('1500','Asset','aset','debit',None),('2100','AP','liabilitas','kredit',None)]:
                c.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal,induk_kode)VALUES(%s,%s,%s,%s,%s,%s)',(tenant,code,name,kind,normal,parent))
            c.execute("INSERT INTO lajur.profil_nonstok_kandidat VALUES(%s,'1500','1400','2100','fixture_pokok_terpisah','SYNTHETIC ONLY')",(tenant,))
    with connect(autocommit=True)as c:
        for key,actor,tenant in (('a',UA,TA),('b',UB,TB)):
            c.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '1 hour')",(web._hash(TOKENS[key]),actor,tenant,web._hash(CSRF)))
    order,asset=acquisition(connect,arrived=accepted)
    if not accepted:
        from penerimaan_fixture import mark_arrived
        mark_arrived(connect,order)
    return order,asset

def probe_candidate(connect):
    from penawaran_fixture import acquisition,event_data,post_event,evidence_id,environment_penawaran,app_penawaran
    from penerimaan_fixture import mark_arrived,document_data
    from app import aset_request_gate,aset_register_gate,aset_nonstok_gate,aset_penerimaan_gate
    order,asset=install_candidate(connect)
    with connect(A)as c:
        gates={g.__name__:g.ready(c)for g in (aset_request_gate,aset_register_gate,aset_nonstok_gate,aset_penerimaan_gate)}
        print('FULL71_GATES',gates,flush=True)
        before=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
        assert gates['app.aset_request_gate']and gates['app.aset_register_gate']and gates['app.aset_penerimaan_gate']
        assert not gates['app.aset_nonstok_gate']and aset_nonstok_gate.operational_ready(c)
    with environment_penawaran(connect),TestClient(app_penawaran(),base_url='https://asset-fixture.up.railway.app')as client:
        assert client.get('/pembelian-aset/'+str(order),headers=headers()).status_code==200
        assert client.get('/pembelian-aset/'+str(order)+'/bukti',headers=headers()).status_code==200
        assert client.get('/pembelian-aset/'+str(order)+'/form/akui',headers=headers()).status_code==503
        empty,empty_asset=acquisition(connect);mark_arrived(connect,empty);proof=uuid4()
        v=dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),revisi='0',**document_data(proof))
        response=client.post(f'/pembelian-aset/{empty}/bukti/{proof}/aksi/catat',data=v,headers=headers(),follow_redirects=False)
        assert response.status_code==303,response.text
        review=dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),revisi='1',penguasaan='belum_jelas',tanggal_penguasaan='',referensi_review='Full0060 HTTP source review, unknown control')
        assert client.post(f'/pembelian-aset/{empty}/bukti/{proof}/aksi/terima',data=review,headers=headers(),follow_redirects=False).status_code==303
        assert client.get(f'/pembelian-aset/{empty}/bukti/{proof}',headers=headers()).status_code==200
        print('FULL71_HTTP_METADATA_READ_WRITE200_303_FINANCE503 true',flush=True)
    try:post_event(connect,order,'akui',event_data('akui'))
    except psycopg.Error as exc:
        print('FULL71_RECOGNITION_HELD',exc.sqlstate,str(exc).splitlines()[0],flush=True)
        assert 'Adapter sumber/penomoran'in str(exc)
    else:raise AssertionError('full ledger posting unexpectedly allowed before owner source contract')
    with connect(A)as c:
        assert c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]==before
        assert c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()==(None,)
        assert c.execute('SELECT count(*)FROM lajur.audit_penerimaan_aset_kandidat WHERE bukti_id=%s',(evidence_id(order),)).fetchone()==(2,)
        print('FULL71_NO_JOURNAL_OR_START_MUTATION true',flush=True)

if __name__=='__main__':
    with cluster()as connect:
        install_full(connect)
        if '--candidate'in sys.argv:probe_candidate(connect)
