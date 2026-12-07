"""Augment the owned disposable register cluster using exact canonical helpers."""
from pathlib import Path
from uuid import UUID,uuid5
from register_fixture import *
from app import aset_nonstok as domain

SUPA,SUPB=UUID(int=901),UUID(int=902)


def function_from(file,name):
    text=(ROOT/'rebuild/migrations'/file).read_text()
    start=text.index('CREATE FUNCTION lajur.'+name+'(')
    end=text.index('END $$;',start)+len('END $$;')if name=='balik_jurnal_berjejak'else text.index('$$;',text.index('AS $$',start))+3
    return text[start:end]


def seed_nonstok(connect):
    version=seed(connect)
    with connect(autocommit=True)as c:
        c.execute('SET ROLE '+OWNER)
        c.execute((ROOT/'rebuild/migrations/0004_kontak.sql').read_text())
        c.execute(function_from('0007_biaya_terutang.sql','akun_biaya_terutang_sesuai'))
        c.execute(function_from('0021_hapus_faktur_jasa.sql','balik_jurnal_berjejak'))
        c.execute('REVOKE ALL ON FUNCTION lajur.akun_biaya_terutang_sesuai(uuid,text,text),lajur.balik_jurnal_berjejak(uuid,uuid,uuid,date,text)FROM PUBLIC')
        c.execute((Path(__file__).parent/'candidate/aset_nonstok.sql').read_text())
        c.execute((Path(__file__).parent/'candidate/aset_penerimaan.sql').read_text())
        c.execute('RESET ROLE')
        for role in (A,B,VIEWER,UNBOUND):
            c.execute('GRANT SELECT ON lajur.kontak,lajur.profil_nonstok_kandidat,lajur.perolehan_nonstok_kandidat,lajur.event_nonstok_kandidat TO '+role)
            c.execute('GRANT SELECT ON lajur.bukti_penerimaan_aset_kandidat,lajur.audit_penerimaan_aset_kandidat TO '+role)
            c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_penerimaan_aset_kandidat(uuid,uuid,uuid,uuid,integer,text,jsonb)TO '+role)
            for signature in ('buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text)','saldo_nonstok_kandidat(uuid)','snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)','simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)'):
                c.execute(f'GRANT EXECUTE ON FUNCTION lajur.{signature} TO {role}')
        for tenant,supplier in ((TA,SUPA),(TB,SUPB)):
            c.execute('''INSERT INTO lajur.kontak VALUES(%s,%s,1,ARRAY['pemasok'],'Pemasok Sintetis','','','','','{}',NULL,true)''',(tenant,supplier))
            for code,name,kind,normal,parent in [('1100','Kas dan Bank','aset','debit',None),('1101','Bank Sintetis','aset','debit','1100'),('1400','Uang Muka Pemasok','aset','debit',None),('1500','Aset Pokok Sintetis','aset','debit',None),('2100','Utang Pemasok','liabilitas','kredit',None)]:
                c.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama,kategori,saldo_normal,induk_kode)VALUES(%s,%s,%s,%s,%s,%s)',(tenant,code,name,kind,normal,parent))
            c.execute("INSERT INTO lajur.profil_nonstok_kandidat VALUES(%s,'1500','1400','2100','fixture_pokok_terpisah','SYNTHETIC ONLY; NO FINANCE/FISCAL APPROVAL')",(tenant,))
    return version


def acquisition(connect,role=A,*,arrived=False,kind='pesanan'):
    asset,ident,key=uuid4(),uuid4(),uuid4();tenant,supplier=(TA,SUPA)if role==A else(TB,SUPB)
    with connect(role)as c:
        c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(asset,uuid4(),'tambah',Jsonb(dict(nomor='AST-'+asset.hex,nama='Aset Sintetis',kategori='Mesin',catatan='Fixture',mode='dengan'))))
        c.execute('SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)',(ident,key,asset,supplier,kind,date(2026,1,10)if kind=='pesanan'else None,'PO-'+ident.hex,'IDR'))
        if arrived:c.execute('SELECT lajur.simpan_aset_register(%s,1,%s,%s,%s)',(asset,uuid4(),'catat_tiba',Jsonb(dict(tanggal='2026-02-10'))))
    if arrived:seed_evidence(connect,ident,role)
    return ident,asset


def event_data(kind,**change):
    ref=str(uuid4());values={
      'dp':dict(tanggal='2026-01-15',jumlah='2000000000',akun_kas='1101',bukti='DP-'+ref),
      'akui':dict(tanggal='2026-02-12',jumlah='10000000000',nomor_tagihan='INV-'+ref,tanggal_tagihan='2026-02-12',bukti='PENGUASAAN-'+ref,scope_pajak='fixture_pokok_terpisah',bunga='0',biaya='0',penerimaan_id=str(UUID(int=0))),
      'alokasi':dict(tanggal='2026-02-12',jumlah='2000000000',bukti='ALOKASI-'+ref,dp_sumber=''),
      'bayar':dict(tanggal='2026-02-18',jumlah='3000000000',akun_kas='1101',bukti='PAY-'+ref),
      'balik':dict(bukti='REVERSE-'+ref)}[kind]
    return values|change


def preview_event(connect,ident,kind,data,role=A,source=None,event=None):
    if kind=='akui'and data.get('penerimaan_id')==str(UUID(int=0)):data['penerimaan_id']=str(evidence_id(ident))
    event=event or uuid4()
    with connect(role)as c:
        snap,fp=c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_nonstok_kandidat(%s,%s,%s,%s,%s)s)x",(ident,event,kind,Jsonb(data),source)).fetchone()
    return event,snap,fp


def post_event(connect,ident,kind,data,role=A,source=None,event=None,key=None,fp=None):
    if fp is None:event,snap,fp=preview_event(connect,ident,kind,data,role,source,event)
    event=event or uuid4();key=key or uuid4()
    with connect(role)as c:
        result=c.execute('SELECT lajur.simpan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s)',(ident,event,key,kind,Jsonb(data),source,fp)).fetchone()[0]
    return result,key,fp


@contextmanager
def environment_nonstok(connect):
    with environment(connect),patch.dict(os.environ,{'LAJUR_ASET_NONSTOK_CANDIDATE_ENABLED':'1','LAJUR_ASET_NONSTOK_ISOLATED_SYNTHETIC':'1','LAJUR_ASET_NONSTOK_CANDIDATE_WRITE_ENABLED':'1'}):yield


def app_nonstok():
    from app import aset_nonstok_web
    from app import aset_bukti_web,aset_penerimaan_web
    result=app();result.include_router(aset_nonstok_web.router);result.include_router(aset_bukti_web.router);result.include_router(aset_penerimaan_web.router);return result


def browser_oracle(connect):
    # saldo is tenant scoped even when the control connection can read all rows.
    results=[]
    for role in (A,B):
        with connect(role)as c:
            results.extend(c.execute('SELECT h.id,lajur.saldo_nonstok_kandidat(h.id),a.tanggal_mulai FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(h.perusahaan_id,h.aset_id)').fetchall())
    return results


def evidence_id(order):return uuid5(UUID('96e7e1bf-b960-49b6-87ba-ab011794c08f'),str(order))

def seed_evidence(connect,order,role=A):
    ident=evidence_id(order)
    with connect(role)as c:
        if c.execute('SELECT 1 FROM lajur.bukti_penerimaan_aset_kandidat WHERE id=%s',(ident,)).fetchone():return ident
        data=dict(jenis='bast',nomor='BAST-SYNTH-'+str(order),digest=hashlib.sha256(str(order).encode()).hexdigest(),tanggal_serah_terima='2026-02-12',tanggal_diterima='2026-02-12',referensi='SYNTHETIC source only; not HMU Finance approval',mengganti='')
        c.execute('SELECT lajur.simpan_penerimaan_aset_kandidat(%s,%s,%s,%s,0,%s,%s)',(order,ident,uuid4(),uuid4(),'catat',Jsonb(data)))
        c.execute('SELECT lajur.simpan_penerimaan_aset_kandidat(%s,%s,%s,%s,1,%s,%s)',(order,ident,uuid4(),uuid4(),'terima',Jsonb(dict(penguasaan='terverifikasi_skenario',tanggal_penguasaan='2026-02-12',referensi_review='Explicit fixture principal-only review, not tax policy'))))
    return ident
