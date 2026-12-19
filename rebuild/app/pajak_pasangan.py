"""Explicit standard VAT pairing; calculation/posting stay in the existing writers."""
from datetime import date
import re
from uuid import UUID
from psycopg.rows import dict_row
from . import pajak

SIGNATURE='lajur.simpan_pajak_pasangan(uuid,uuid,uuid,uuid,uuid,uuid,integer,text,text,date,date,numeric,text,text,text,text,boolean)'
FIELDS=('nama','mulai','sampai','tarif','akun_masukan','akun_keluaran','referensi','pasal','gantikan_terbuka','pemetaan_dikonfirmasi','beli_id','jual_id','permintaan_id','beli_versi_id','jual_versi_id')
ALLOWED=set(FIELDS)|{'csrf','company','revisi'}
# Frozen source body fingerprint, independent of business-function pins.
BODY_MD5='0c64b8016688d60cdcab40503e5ea4be'


def ready(conn):
    from . import pajak_pasangan_startup as extension
    if not extension.feature_ready(conn):return False
    row=conn.execute("""WITH relations AS(SELECT relowner,relrowsecurity,relforcerowsecurity FROM pg_catalog.pg_class
      WHERE oid IN(to_regclass('lajur.pajak_pasangan'),to_regclass('lajur.versi_pajak_pasangan'))),
    writer AS(SELECT * FROM pg_catalog.pg_proc WHERE oid=to_regprocedure(%s))
    SELECT (SELECT count(*)=2 AND bool_and(relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity)FROM relations)
      AND EXISTS(SELECT FROM writer WHERE proowner='lajur_pilot_owner'::regrole AND prosecdef
       AND proconfig=ARRAY['search_path=pg_catalog']::text[] AND md5(prosrc)=%s
       AND NOT EXISTS(SELECT FROM aclexplode(coalesce(proacl,acldefault('f',proowner)))a WHERE a.grantee=0))""",(SIGNATURE,BODY_MD5)).fetchone()
    return row==(True,)


def command(ident,data):
    if set(data)-ALLOWED:raise pajak.IsianTidakValid('Kolom pengaturan PPN tidak tersedia.')
    for key in data:
        values=data.getlist(key)
        if len(values)!=1 or not isinstance(values[0],str) or any(ord(c)<32 or 127<=ord(c)<=159 for c in values[0]):
            raise pajak.IsianTidakValid('Setiap isian harus satu nilai teks tanpa karakter kendali.')
    raw={key:data.get(key,'').strip() for key in FIELDS}
    if raw['pemetaan_dikonfirmasi']!='1':raise pajak.IsianTidakValid('Konfirmasi bahwa kedua akun sudah ditinjau untuk PPN perusahaan ini.')
    try:
        root=UUID(str(ident));ids=[UUID(raw[key])for key in('beli_id','jual_id','permintaan_id','beli_versi_id','jual_versi_id')]
    except(ValueError,TypeError):raise pajak.IsianTidakValid('Identitas pengaturan tidak valid.')from None
    if len(set([root,*ids]))!=6:raise pajak.IsianTidakValid('Identitas kedua arah harus berbeda.')
    rev=data.get('revisi','')
    if not re.fullmatch(r'[0-9]{1,6}',rev):raise pajak.IsianTidakValid('Revisi pengaturan tidak valid.')
    common=dict(kode='PPN-'+root.hex.upper(),nama=raw['nama'],mulai=raw['mulai'],sampai=raw['sampai'],perlakuan='terutang',
      tarif=raw['tarif'],metode='umum',pembilang='1',penyebut='1',referensi=raw['referensi'],pasal=raw['pasal'],
      gantikan_terbuka=raw['gantikan_terbuka']=='1')
    if raw['gantikan_terbuka']not in('','1'):raise pajak.IsianTidakValid('Konfirmasi masa berlaku tidak valid.')
    buy=pajak.parameters(dict(common,arah='beli',akun=raw['akun_masukan']))
    sell=pajak.parameters(dict(common,arah='jual',akun=raw['akun_keluaran']))
    if not raw['akun_masukan']or not raw['akun_keluaran']:raise pajak.IsianTidakValid('Lengkapi kedua akun PPN; jangan menggunakan pemetaan yang belum pasti.')
    return (root,ids[0],ids[1],ids[2],ids[3],ids[4],int(rev),buy[0],buy[1],buy[3],buy[4],buy[6],buy[10],sell[10],buy[11],buy[12],buy[13])


def save(conn,params):
    return conn.execute('SELECT lajur.simpan_pajak_pasangan('+','.join(['%s']*17)+')',params).fetchone()[0]


def family(conn):
    with conn.cursor(row_factory=dict_row)as cur:
        root=cur.execute("""SELECT x.id,x.beli_id,x.jual_id,b.nama,b.kode,b.revisi,j.revisi AS jual_revisi,
         b.aktif AS beli_aktif,j.aktif AS jual_aktif,(statement_timestamp()AT TIME ZONE'Asia/Jakarta')::date AS today
         FROM lajur.pajak_pasangan x JOIN lajur.pajak b ON(b.perusahaan_id,b.id)=(x.perusahaan_id,x.beli_id)
         JOIN lajur.pajak j ON(j.perusahaan_id,j.id)=(x.perusahaan_id,x.jual_id)
         WHERE x.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())""").fetchone()
        if root is None:return None
        versions=cur.execute("""SELECT x.revisi,x.permintaan_id,x.beli_versi_id,x.jual_versi_id,b.mulai,
         coalesce(b.sampai,(SELECT min(n.mulai)-1 FROM lajur.versi_pajak n WHERE(n.perusahaan_id,n.pajak_id)=(b.perusahaan_id,b.pajak_id)AND n.mulai>b.mulai))AS sampai,
         b.tarif,b.akun AS akun_masukan,j.akun AS akun_keluaran,b.referensi,b.pasal,b.gantikan_terbuka,
         ri.nama AS nama_masukan,rj.nama AS nama_keluaran,
         ROW(b.mulai,b.sampai,b.perlakuan,b.tarif,b.metode,b.pembilang,b.penyebut,b.referensi,b.pasal)
          IS NOT DISTINCT FROM ROW(j.mulai,j.sampai,j.perlakuan,j.tarif,j.metode,j.pembilang,j.penyebut,j.referensi,j.pasal)AS dasar_sama,
         b.metode='umum'AND b.perlakuan='terutang'AND b.pembilang=1 AND b.penyebut=1 AS profil_sesuai
         FROM lajur.versi_pajak_pasangan x JOIN lajur.versi_pajak b ON(b.perusahaan_id,b.pajak_id,b.id)=(x.perusahaan_id,x.beli_id,x.beli_versi_id)
         JOIN lajur.versi_pajak j ON(j.perusahaan_id,j.pajak_id,j.id)=(x.perusahaan_id,x.jual_id,x.jual_versi_id)
         LEFT JOIN lajur.rekening ri ON(ri.perusahaan_id,ri.kode)=(x.perusahaan_id,b.akun)
         LEFT JOIN lajur.rekening rj ON(rj.perusahaan_id,rj.kode)=(x.perusahaan_id,j.akun)
         WHERE(x.perusahaan_id,x.pasangan_id)=((SELECT perusahaan_id FROM lajur.konteks()),%s)ORDER BY b.mulai DESC,x.revisi DESC""",(root['id'],)).fetchall()
        choices=account_choices(conn)
        eligible_buy={x[0]for x in choices['beli']};eligible_sell={x[0]for x in choices['jual']}
        for v in versions:
            v['masukan_sesuai']=v['akun_masukan']in eligible_buy;v['keluaran_sesuai']=v['akun_keluaran']in eligible_sell
        root['versions']=versions
        root['current']=next((v for v in versions if v['mulai']<=root['today']and(v['sampai']is None or v['sampai']>=root['today'])),None)
        root['scheduled']=[v for v in versions if v['mulai']>root['today']]
        root['latest']=versions[0]if versions else None
        latest_ids=cur.execute('SELECT pajak_id,id FROM lajur.versi_pajak WHERE pajak_id=ANY(%s::uuid[])ORDER BY pajak_id,mulai DESC',( [root['beli_id'],root['jual_id']],)).fetchall()
        actual={}
        for v in latest_ids:actual.setdefault(v['pajak_id'],v['id'])
        root['synchronized']=bool(root['latest'])and root['revisi']==root['jual_revisi']and actual.get(root['beli_id'])==root['latest']['beli_versi_id']and actual.get(root['jual_id'])==root['latest']['jual_versi_id']
        return root


def linked(conn,ident):
    return conn.execute('SELECT id FROM lajur.pajak_pasangan WHERE beli_id=%s OR jual_id=%s',(ident,ident)).fetchone()


def account_choices(conn):
    # Read-only structural mirrors of the canonical validators (which are internal,
    # not staff-executable). The SECURITY DEFINER save revalidates under its locks.
    # RLS remains enabled; purpose is chosen and confirmed explicitly by admin.
    buy=conn.execute("""WITH RECURSIVE kas(kode)AS(
      SELECT kode FROM lajur.rekening WHERE kode='1100'AND kategori='aset'
      UNION SELECT r.kode FROM lajur.rekening r JOIN kas k ON r.induk_kode=k.kode WHERE r.kategori='aset')
      SELECT r.kode,r.nama FROM lajur.rekening r WHERE r.aktif AND r.kategori='aset'AND r.saldo_normal='debit'
      AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.induk_kode=r.kode AND c.aktif)
      AND NOT EXISTS(SELECT FROM lajur.profil_persediaan p WHERE p.akun_persediaan=r.kode)
      AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok s WHERE s.akun_persediaan=r.kode)
      AND NOT EXISTS(SELECT FROM kas WHERE kas.kode=r.kode)ORDER BY lower(r.nama),r.kode""").fetchall()
    sell=conn.execute("""SELECT r.kode,r.nama FROM lajur.rekening r WHERE r.aktif AND r.kategori='liabilitas'
      AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.induk_kode=r.kode AND c.aktif)ORDER BY lower(r.nama),r.kode""").fetchall()
    return dict(beli=buy,jual=sell)


def consumer_model(conn,day):
    if not ready(conn):return None,None
    model=family(conn)
    if not model:return None,None
    if not(model['synchronized']and model['beli_aktif']and model['jual_aktif']):return model,None
    if not isinstance(day,date):
        try:day=date.fromisoformat(day)
        except(ValueError,TypeError):
            try:day=__import__('datetime').datetime.strptime(day,'%d-%m-%Y').date()
            except(ValueError,TypeError):return model,None
    valid=next((v for v in model['versions']if v['mulai']<=day and(v['sampai']is None or day<=v['sampai'])),None)
    if valid and not all(valid[k]for k in('masukan_sesuai','keluaran_sesuai','dasar_sama','profil_sesuai')):valid=None
    return model,valid


def sale_captions(conn,items,selected,day):
    model,valid=consumer_model(conn,day)
    if not model:return items
    from .pajak_pasangan_tampilan import label
    paired={str(v['jual_versi_id']):v for v in model['versions']}
    chosen={str(x)for x in selected};valid_id=str(valid['jual_versi_id'])if valid else None
    result=[]
    for ident,caption in items:
        v=paired.get(str(ident))
        if v is None:result.append((ident,caption));continue
        if str(ident)==valid_id:result.append((ident,model['nama']+' '+label(v)))
        elif str(ident)in chosen:result.append((ident,model['nama']+' '+label(v)+' · tidak berlaku pada tanggal ini; pilih kembali'))
    return result
