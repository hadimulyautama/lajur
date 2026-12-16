"""Candidate manual-bank API. Only the isolated QA router currently imports it.

No posting, tenant override, identity writer, or implicit matching is exposed.
"""
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from . import rekonsiliasi_bank as reader


MAX_MINOR=100000000000000

def minor(value):
    if type(value)is not str or not re.fullmatch(r'[0-9]{1,13}(?:[.,][0-9]{1,2})?',value):
        raise ValueError('Isi nominal rupiah positif tanpa pemisah ribuan; maksimal dua desimal.')
    whole,_,fraction=value.replace(',','.').partition('.')
    result=int(whole)*100+int((fraction+'00')[:2])
    if not 0<result<=MAX_MINOR:raise ValueError('Nominal harus positif dan tidak melebihi batas.')
    return result


def pairs(banks,journals,amounts):
    if not len(banks)==len(journals)==len(amounts)or not 1<=len(banks)<=50:
        raise ValueError('Isi paling banyak 50 pasangan.')
    result=[]
    for bank,journal,amount in zip(banks,journals,amounts,strict=True):
        if not bank and not journal and not amount:continue
        try:
            ident,ordinal=journal.rsplit(':',1)
            if not re.fullmatch(r'[1-9][0-9]{0,2}',ordinal):raise ValueError()
            result.append(dict(baris_bank=str(UUID(bank)),jurnal=str(UUID(ident)),urutan=int(ordinal),jumlah_minor=minor(amount)))
        except (ValueError,AttributeError)as exc:raise ValueError('Pilih kedua bukti dan isi nominal setiap pasangan.')from exc
    if not result:raise ValueError('Isi setidaknya satu pasangan.')
    return result


def review(conn,account,revision,allocations):
    """Preview in one tenant snapshot; final SQL revalidates under its locks."""
    reader.require_snapshot(conn)
    context=reader.read(conn,account,size=10)
    if not context['aktif']:raise ValueError('Rekening nonaktif tidak dapat dicocokkan baru.')
    if type(revision)is not int or revision!=context['revisi']:raise ValueError('Bukti berubah. Muat ulang dan periksa pasangan.')
    if type(allocations)is not list or not 1<=len(allocations)<=50:raise ValueError('Pasangan tidak sah.')
    result=[];totals={};capacity={};seen=set();total=0;dates=set()
    for p in allocations:
        if type(p)is not dict or set(p)!={'baris_bank','jurnal','urutan','jumlah_minor'}or type(p['urutan'])is not int or not 1<=p['urutan']<=999 or type(p['jumlah_minor'])is not int or not 0<p['jumlah_minor']<=MAX_MINOR:raise ValueError('Alokasi tidak sah.')
        total+=p['jumlah_minor']
        if total>MAX_MINOR:raise ValueError('Total alokasi melebihi batas.')
        bank,journal=str(UUID(p['baris_bank'])),str(UUID(p['jurnal']));edge=(bank,journal,p['urutan'])
        if edge in seen:raise ValueError('Pasangan yang sama diisi berulang.')
        seen.add(edge)
        b=conn.execute('SELECT tanggal,referensi,deskripsi,jumlah_minor FROM lajur.kas_bank_baris_bank WHERE akun=%s AND id=%s AND NOT EXISTS(SELECT FROM lajur.kas_bank_bukti_peristiwa e WHERE(e.perusahaan_id,e.asal_id)=(kas_bank_baris_bank.perusahaan_id,kas_bank_baris_bank.id))',(account,bank)).fetchone()
        j=conn.execute('SELECT j.tanggal,j.keterangan,b.debit-b.kredit FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE b.akun=%s AND b.jurnal_id=%s AND b.urutan=%s',(account,journal,p['urutan'])).fetchone()
        if not b or not j or not b[3]or not j[2]or (b[3]>0)!=(j[2]>0):raise ValueError('Bukti tidak tersedia atau arah kedua sisi berbeda.')
        for date in (b[0],j[0]):
            if date not in dates:
                if conn.execute('SELECT lajur.periode_jurnal_manual35(%s)',(date,)).fetchone()!=(True,):raise ValueError('Tanggal bukti atau jurnal tidak memiliki satu periode terbuka.')
                dates.add(date)
        for key,value,condition,args in [('b:'+bank,b[3],'x.baris_bank_id=%s',(bank,)),('j:'+journal+':'+str(p['urutan']),j[2],'(x.jurnal_id,x.urutan)=(%s,%s)',(journal,p['urutan']))]:
            if key not in capacity:
                used=conn.execute('SELECT COALESCE(sum(x.jumlah_minor),0)FROM lajur.kas_bank_alokasi x WHERE '+condition+' AND '+reader.ACTIVE,args).fetchone()[0]
                capacity[key]=abs(int(value))-int(used)
            totals[key]=totals.get(key,0)+p['jumlah_minor']
            if totals[key]>capacity[key]:raise ValueError('Nominal melebihi sisa salah satu bukti.')
        result.append(dict(bank=b,jurnal=j,alokasi=p))
    for row in result:
        bkey='b:'+str(UUID(row['alokasi']['baris_bank']));jkey='j:'+str(UUID(row['alokasi']['jurnal']))+':'+str(row['alokasi']['urutan'])
        row.update(bank_sisa_sebelum=capacity[bkey],bank_sisa_sesudah=capacity[bkey]-totals[bkey],jurnal_sisa_sebelum=capacity[jkey],jurnal_sisa_sesudah=capacity[jkey]-totals[jkey])
    return result


def write(conn,operation,key,revision,payload):
    if operation not in('manual','cocok','batal','bukti_ubah')or type(revision)is not int or revision<0:raise ValueError('Permintaan tidak sah.')
    # Function name is selected from this closed enum; values are always bound.
    query={'manual':'SELECT lajur.kas_bank_manual7(%s,%s,%s)','cocok':'SELECT lajur.kas_bank_cocok7(%s,%s,%s)','batal':'SELECT lajur.kas_bank_batal7(%s,%s,%s)','bukti_ubah':'SELECT lajur.kas_bank_bukti_ubah7(%s,%s,%s)'}[operation]
    return conn.execute(query,(UUID(str(key)),revision,Jsonb(payload))).fetchone()[0]
