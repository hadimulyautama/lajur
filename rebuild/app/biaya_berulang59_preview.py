"""Resolve scheduled tax intent for a read-only preview; never calculate or post tax.

The canonical ordinary Biaya preview owns amounts and rounding. Selection is
latest effective version FIRST, then supported-method validation: no fallback.
The write resolver independently locks and revalidates before canonical posting.
"""
from copy import deepcopy
from datetime import date,timedelta
from uuid import UUID
from .dokumen_biaya import DokumenTidakValid,MAX_ITEM
from .tampilan_tanggal import tanggal_tampil

VERSION_SQL="""WITH scope AS(SELECT perusahaan_id FROM lajur.konteks()),
 requested AS(SELECT DISTINCT unnest(%s::uuid[])id)
 SELECT r.id,p.aktif,p.arah,p.kode,p.nama,v.id,v.mulai,
   coalesce(v.sampai,(SELECT min(n.mulai)-1 FROM lajur.versi_pajak n
     WHERE(n.perusahaan_id,n.pajak_id)=(p.perusahaan_id,p.id)AND n.mulai>v.mulai)),
   v.metode,v.perlakuan,v.tarif
 FROM requested r CROSS JOIN scope
 LEFT JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(scope.perusahaan_id,r.id)
 LEFT JOIN LATERAL(SELECT x.* FROM lajur.versi_pajak x
   WHERE(x.perusahaan_id,x.pajak_id)=(p.perusahaan_id,p.id)AND x.mulai<=%s::date
   ORDER BY x.mulai DESC LIMIT 1)v ON true
"""
CHOICES_SQL="""WITH scope AS(SELECT perusahaan_id FROM lajur.konteks()),visible AS(
 SELECT p.id,p.kode,p.nama,p.aktif FROM lajur.pajak p CROSS JOIN scope
 WHERE p.perusahaan_id=scope.perusahaan_id AND p.aktif AND p.arah='beli'
 ORDER BY p.kode,p.id LIMIT 80), retained AS(
 SELECT p.id,p.kode,p.nama,p.aktif FROM lajur.pajak p CROSS JOIN scope
 WHERE p.perusahaan_id=scope.perusahaan_id AND p.arah='beli'AND p.id=ANY(%s::uuid[]))
 SELECT DISTINCT id,kode,nama,aktif FROM(SELECT * FROM visible UNION ALL SELECT * FROM retained)x
 ORDER BY kode,id
"""


def taxed(raw):
    return any(row.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'for row in raw.get('item',[]))


def _id(value):
    try:
        result=UUID(str(value))
        if str(result)!=str(value):raise ValueError
        return result
    except(ValueError,TypeError,AttributeError):
        raise DokumenTidakValid('Pilih pajak pembelian yang tersedia pada perusahaan aktif.')from None


def choices(conn,values):
    # Rendering invalid input must preserve the error/form, not raise a second
    # UUID exception. Canonical normalize/isian still reject it before saving.
    retained=[]
    for row in values.get('items',[]):
        if not row.get('pajak_id'):continue
        try:ident=_id(row['pajak_id'])
        except DokumenTidakValid:continue
        if ident not in retained:retained.append(ident)
    if len(retained)>MAX_ITEM:raise DokumenTidakValid('Pilihan pajak terlalu banyak.')
    return [(str(ident),str(code)+' · '+str(name)+(' · nonaktif'if not active else''))
            for ident,code,name,active in conn.execute(CHOICES_SQL,(retained,)).fetchall()]


def isian(conn,raw,day):
    """Return canonical ordinary rows plus trusted labels, not monetary results."""
    items=raw.get('item')
    if type(day)is not date or type(items)is not list or not 1<=len(items)<=MAX_ITEM:
        raise DokumenTidakValid('Tanggal atau item pratinjau tidak valid.')
    roots=list(dict.fromkeys(_id(row.get('pajak_id'))for row in items
                              if row.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'))
    catalogue={}
    if roots:
        for record in conn.execute(VERSION_SQL,(roots,day)).fetchall():
            root,*value=record
            if str(root)in catalogue:raise DokumenTidakValid('Versi pajak pada tanggal kejadian ambigu.')
            catalogue[str(root)]=value
    result=[];labels={}
    for number,source in enumerate(items,1):
        row=deepcopy(source);row.pop('pajak_id',None)
        try:due=(day+timedelta(days=row.pop('tempo_hari'))).isoformat()
        except(OverflowError,ValueError,TypeError):
            raise DokumenTidakValid('Item '+str(number)+': tempo pembayaran melewati batas tanggal.')from None
        mode=row.get('mode_pajak','tanpa_pajak')
        if mode=='tanpa_pajak':version='';row['kredit_ppn']=''
        else:
            values=catalogue.get(str(source.get('pajak_id')))
            if not values:raise DokumenTidakValid('Item '+str(number)+': pajak tidak tersedia di perusahaan aktif.')
            active,direction,code,name,version,start,end,method,treatment,rate=values
            if not active or direction!='beli':
                raise DokumenTidakValid('Item '+str(number)+': katalog pajak pembelian tidak aktif.')
            if version is None or start is None or day<start or(end is not None and day>end):
                raise DokumenTidakValid('Item '+str(number)+': tidak ada versi pajak yang berlaku pada tanggal kejadian.')
            if method!='umum'or treatment not in('terutang','nol')or rate is None:
                raise DokumenTidakValid('Item '+str(number)+': versi pajak yang berlaku belum didukung; tidak diganti dengan versi lama.')
            version=str(version)
            labels[version]=str(code)+' · '+str(name)+' · '+format(rate,'f')+'% · mulai '+tanggal_tampil(start)
        row.update(mode_bayar='terutang',akun_kas='',jatuh_tempo=due,versi_pajak=version)
        result.append(row)
    return result,labels
