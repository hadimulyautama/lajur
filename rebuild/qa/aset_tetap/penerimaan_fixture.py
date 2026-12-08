"""Explicit synthetic document evidence helpers; no hosted attachment/data."""
from penawaran_fixture import *

def mark_arrived(connect,order,role=A):
    with connect(role)as c:
        asset=c.execute('SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE id=%s',(order,)).fetchone()[0]
        rev=c.execute('SELECT revisi FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()[0]
        c.execute('SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)',(asset,rev,uuid4(),'catat_tiba',Jsonb(dict(tanggal='2026-02-10'))))
    return asset

def document_data(ident,**change):return dict(jenis='bast',nomor='BAST-'+str(ident),digest=hashlib.sha256(str(ident).encode()).hexdigest(),tanggal_serah_terima='2026-02-12',tanggal_diterima='2026-02-15',referensi='Synthetic doc:'+str(ident),mengganti='')|change

def evidence_action(connect,order,ident,action,data,revision=0,role=A,event=None,key=None):
    event,key=event or uuid4(),key or uuid4()
    with connect(role)as c:result=c.execute('SELECT lajur.simpan_penerimaan_aset_kandidat(%s,%s,%s,%s,%s,%s,%s)',(order,ident,event,key,revision,action,Jsonb(data))).fetchone()[0]
    return result,key

def record_document(connect,order,role=A,ident=None,**change):
    ident=ident or uuid4();data=document_data(ident,**change);event,key=evidence_action(connect,order,ident,'catat',data,role=role)
    return ident,data,event,key

def accept_document(connect,order,ident,role=A,*,clear=True,revision=1,day='2026-02-12'):
    return evidence_action(connect,order,ident,'terima',dict(penguasaan='terverifikasi_skenario'if clear else'belum_jelas',tanggal_penguasaan=day if clear else'',referensi_review='Explicit fixture review only; tax policy separate'),revision,role)
