"""Asset goods adapter on shared procurement documents and settlement engines.

No journal, stock, payment or valuation calculation lives in this controller
adapter. PostgreSQL validates source facts and owns atomic recognition.
"""
from copy import deepcopy
from decimal import Decimal
from uuid import UUID,uuid4
import re
from psycopg.types.json import Jsonb
from . import pembelian_dokumen as documents
from . import purchase_form_defaults225 as account_defaults,purchase_defaults224 as default_errors
from .isian_tanggal import parse as parse_day
from .jurnal import nilai_minor
from .tampilan_tanggal import hari_ini

BASE='/pembelian-aset'
DETAIL=BASE+'/dokumen/'
STAGES=(('penawaran','Penawaran'),('pemesanan','Pemesanan'),('penerimaan','Penerimaan'),('tagihan','Tagihan & Pembayaran'))
STAGE_STATUSES={
 'penawaran':dict(tercatat='Tercatat',disetujui='Disetujui',dipesan='Pemesanan sudah dibuat',ditolak='Ditolak',dibatalkan='Dibatalkan',dihapus='Dihapus'),
 'pemesanan':dict(disetujui='Pemesanan tercatat',dibatalkan='Dibatalkan',dihapus='Dihapus'),
 'penerimaan':dict(belum_diterima='Belum diterima',diterima='Diterima',penerimaan_dibatalkan='Penerimaan dibatalkan',dibatalkan='Dibatalkan',dihapus='Dihapus'),
 'tagihan':dict(belum_diterima='Belum diterima',penerimaan_dibatalkan='Penerimaan dibatalkan',siap_ditagih='Siap ditagih',belum_dibayar='Belum dibayar',sebagian='Dibayar sebagian',lunas='Lunas',dibatalkan='Dibatalkan',dihapus='Dihapus'),
}
FINANCE_FIELDS={
    'dp':('tanggal','jumlah','akun_dp','akun_kas','bukti'),
    'akui':('tanggal','tanggal_tagihan','nomor_tagihan','penerimaan','akun_utang','akun_dp','bukti'),
    'alokasi':('tanggal','jumlah','dp_sumber','bukti'),
    'bayar':('tanggal','jumlah','akun_kas','bukti'),
    'balik':('bukti',),
}
CONTROL=('csrf','company','permintaan','event','asal','fingerprint')


def get(conn,ident,*,full_units=False):
    from .list_paging import size,page
    limit=size();unit_page=page('unit_page');event_page=page('event_page');pay_page=page('pay_page')
    item=documents.get(conn,ident)
    if item is None:return None
    item['versions']=documents.history(conn,ident,page=page('version_page'),size=limit)
    item['receipt']=conn.execute('SELECT to_jsonb(x)FROM lajur.penerimaan_pembelian65 x WHERE dokumen_id=%s ORDER BY revisi DESC LIMIT 1',(ident,)).fetchone()
    item['receipt']=item['receipt'][0]if item['receipt']else None
    item['units']=conn.execute('''SELECT u.id,u.item_id,u.jumlah,u.serial,u.lokasi,u.snapshot,i.aset_id,a.nomor
     FROM lajur.unit_penerimaan_pembelian65 u LEFT JOIN lajur.identitas_unit_pembelian65 i
     ON(i.perusahaan_id,i.dokumen_id,i.unit_id,i.revisi_penerimaan)=(u.perusahaan_id,u.dokumen_id,u.id,u.revisi)
     LEFT JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(i.perusahaan_id,i.aset_id)
     WHERE u.dokumen_id=%s AND u.revisi=%s ORDER BY u.urutan LIMIT %s OFFSET %s''',(ident,item['receipt']['revisi']if item['receipt']else 0,201 if full_units else limit+1,0 if full_units else(unit_page-1)*limit)).fetchall()
    item['events']=conn.execute('SELECT id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,snapshot FROM lajur.peristiwa_pembelian_aset65 WHERE dokumen_id=%s ORDER BY waktu,id LIMIT %s OFFSET %s',(ident,limit+1,(event_page-1)*limit)).fetchall()
    from . import supplier_money_read71 as supplier_money
    money=supplier_money.installed(conn)
    payment_page=None;payment_position=None
    if money:
        from .pembelian_barang import today
        payment_position=supplier_money.position(conn,ident,cutoff=today())
        payment_page=supplier_money.history(conn,ident,page=pay_page,size=limit)if payment_position['history_count']else dict(rows=[],groups={},actions={},more=False,total=0)
        item['payments']=[(r[0],r[2],r[1],r[3],r[4],r[8],r[7],dict(akun_kas=dict(kode=r[5],nama=r[6])))for r in payment_page['rows']]
        item['payment_groups']=payment_page['groups'];item['payment_actions']=payment_page['actions'];item['payment_singles']=payment_page.get('singles',{})
    else:
        item['payments']=conn.execute('SELECT id,jenis,asal_id,tanggal,jumlah,referensi,jurnal_id,snapshot FROM lajur.pembayaran_pembelian WHERE tagihan_id=%s ORDER BY waktu,id LIMIT %s OFFSET %s',(ident,limit+1,(pay_page-1)*limit)).fetchall()
    item['balance']=conn.execute("SELECT lajur.saldo_pengadaan65('dokumen',%s)",(ident,)).fetchone()[0]
    item['paging']={key:dict(page=n,more=len(item[field])>limit,count=min(limit,len(item[field])))for key,field,n in(('unit_page','units',unit_page),('event_page','events',event_page),('pay_page','payments',pay_page),('version_page','versions',page('version_page')))}
    if money:
        item['paging']['pay_page']=dict(page=pay_page,more=payment_page['more'],count=min(limit,max(0,payment_page['total']-(pay_page-1)*limit)))
    for field in('events','versions')if money else('events','payments','versions'):item[field]=item[field][:limit]
    if not full_units:item['units']=item['units'][:limit]
    ids=[x[0]for x in item['events']+item['payments']]
    item['reversed_ids']={str(x[0])for x in conn.execute('SELECT asal_id FROM lajur.peristiwa_pembelian_aset65 WHERE asal_id=ANY(%s::uuid[])UNION ALL SELECT asal_id FROM lajur.pembayaran_pembelian WHERE asal_id=ANY(%s::uuid[])',(ids,ids)).fetchall()}
    item['has_finance'],item['has_plan'],item['settlement_history']=conn.execute('''SELECT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE dokumen_id=%s)OR EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE tagihan_id=%s),EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u JOIN lajur.rencana_susut_aset_kandidat p ON(p.perusahaan_id,p.aset_id)=(u.perusahaan_id,u.aset_id)WHERE u.dokumen_id=%s),
     EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE tagihan_id=%s)OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE dokumen_id=%s AND jenis='alokasi')''',(ident,ident,ident,ident,ident)).fetchone()
    if money:
        item['reversed_ids'].update(str(r[1])for r in payment_page['rows']if r[2]=='balik'and r[1]is not None)
        item['has_finance']=item['has_finance']or payment_position['history_count']>0
        item['settlement_history']=item['settlement_history']or payment_position['history_count']>0
    return item


def listing(conn,stage,*,q='',status='semua',page=1,size=20):
    if stage not in STAGE_STATUSES or type(q)is not str or len(q)>160 or status not in('semua',*STAGE_STATUSES[stage])or type(page)is not int or not 1<=page<=100000 or size not in(10,20,50,100):
        raise documents.Invalid('filter','Filter atau halaman Pembelian Aset tidak sah.')
    kinds={'penawaran':('penawaran',),'pemesanan':('pesanan',),'penerimaan':('pesanan','pembelian'),'tagihan':('pesanan','pembelian')}[stage]
    joins='';amount='b.total_minor'
    if stage=='penawaran':state="CASE WHEN b.pesanan IS NOT NULL THEN'dipesan'ELSE b.status END"
    elif stage=='pemesanan':state='b.status'
    else:
        joins=" LEFT JOIN LATERAL(SELECT r.status FROM lajur.penerimaan_pembelian65 r WHERE r.dokumen_id=b.id ORDER BY r.revisi DESC LIMIT 1)r ON true"
        receipt="CASE WHEN r.status='diterima'THEN'diterima'WHEN r.status='dibatalkan'THEN'penerimaan_dibatalkan'ELSE'belum_diterima'END"
        if stage=='penerimaan':state=receipt
        else:
            joins+=" CROSS JOIN LATERAL(SELECT lajur.saldo_pengadaan65('dokumen',b.id)balance)s"
            state="CASE WHEN(s.balance->>'akui_aktif')::integer=0 THEN CASE WHEN r.status='diterima'THEN'siap_ditagih'WHEN r.status='dibatalkan'THEN'penerimaan_dibatalkan'ELSE'belum_diterima'END WHEN(s.balance->>'utang')::numeric=0 THEN'lunas'WHEN(s.balance->>'bayar')::numeric+(s.balance->>'alokasi')::numeric>0 THEN'sebagian'ELSE'belum_dibayar'END"
            amount="CASE WHEN(s.balance->>'akui_aktif')::integer>0 THEN(s.balance->>'gross')::numeric ELSE b.total_minor END"
        state="CASE WHEN b.status IN('dibatalkan','dihapus')THEN b.status ELSE "+state+' END'
    query='WITH projected AS(SELECT b.*,'+state+' stage_status,'+amount+' stage_amount FROM('+documents.READ+' WHERE '+documents.ASSET_PURPOSE+')b('+','.join(documents.NAMES)+')'+joins+''' WHERE b.jenis=ANY(%s::text[])
     AND(%s=''OR strpos(lower(b.nomor||' '||coalesce(b.snapshot->'pemasok'->>'nama','')||' '||(b.snapshot->'isian'->'item')::text),lower(%s))>0))
     SELECT * FROM projected WHERE(%s='semua'OR stage_status=%s)ORDER BY tanggal DESC,id LIMIT %s OFFSET %s'''
    rows=conn.execute(query,(list(kinds),q,q,status,status,size+1,(page-1)*size)).fetchall()
    names=documents.NAMES+('stage_status','stage_amount')
    return dict(items=[dict(zip(names,row))for row in rows[:size]],more=len(rows)>size)


def payment_status(balance):
    """The bill list's own reading of one balance; no new calculation."""
    if not balance['akui_aktif']:return ''
    return STAGE_STATUSES['tagihan']['lunas'if int(balance['utang'])==0 else'sebagian'if int(balance['bayar'])+int(balance['alokasi'])>0 else'belum_dibayar']


def source_names(conn,record):
    """Names of the accounts and assets a booked bill already points at. Read only."""
    snapshots=[x[8]for x in record['events']if x[1]=='akui'];units=[u for s in snapshots for u in s.get('basis_unit',[])]
    codes={str(x[k])for s in snapshots for k,rows in(('akun_aset',s.get('data',{}).get('item',[])),('akun_aset',s.get('basis_unit',[])),('akun_pajak',s.get('item_pajak',[])))for x in rows if x.get(k)}
    names=dict(conn.execute('SELECT kode,nama FROM lajur.rekening WHERE kode=ANY(%s)',(sorted(codes),)).fetchall())if codes else{}
    assets={str(r[0]):r[1:]for r in conn.execute('''SELECT i.unit_id,a.id,a.nomor,a.nama FROM lajur.identitas_unit_pembelian65 i
     JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(i.perusahaan_id,i.aset_id)WHERE i.dokumen_id=%s AND i.unit_id=ANY(%s::uuid[])''',(record['id'],[str(u['unit'])for u in units])).fetchall()}if units else{}
    return dict(akun=names,aset=assets)


def accounts(conn):
    from .kas_bank import KELOMPOK
    rows=conn.execute(KELOMPOK+'''SELECT r.kode,r.nama,r.kategori,r.saldo_normal,r.kode IN(SELECT kode FROM kas),
      EXISTS(SELECT FROM lajur.profil_persediaan p WHERE(p.perusahaan_id,p.akun_persediaan)=(r.perusahaan_id,r.kode))
      OR EXISTS(SELECT FROM lajur.peristiwa_stok p WHERE(p.perusahaan_id,p.akun_persediaan)=(r.perusahaan_id,r.kode))
      FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)
      ORDER BY r.kode''').fetchall()
    result=dict(aset=[],dp=[],utang=[],kas=[])
    for code,name,category,normal,cash,inventory in rows:
        value=dict(value=code,label=code+' · '+name)
        if category=='aset'and normal=='debit'and not cash and not inventory:result['aset'].append(value);result['dp'].append(value)
        if category=='liabilitas'and normal=='kredit':result['utang'].append(value)
        if cash and code!='1100'and normal=='debit':result['kas'].append(value)
    return result


def duplicate_values(record):
    raw=deepcopy(record['snapshot']['isian'])
    raw.update(tanggal=hari_ini().isoformat(),berlaku_sampai='',nomor_pemasok='')
    for row in raw['item']:row['id']=str(uuid4())
    return raw


def envelope(data,fields,*,item_fields=(),max_items=40):
    pairs=list(data.multi_items())
    if len(pairs)>1200 or len({k for k,v in pairs})!=len(pairs)or any(type(v)is not str or len(v)>2000 for k,v in pairs):
        raise documents.Invalid('form','Isian berulang, terlalu panjang atau tidak sesuai.')
    values=dict(pairs);fixed=set(CONTROL+tuple(fields));rows={}
    if not fixed<=values.keys():raise documents.Invalid('form','Isian belum lengkap.')
    for key,value in pairs:
        if key in fixed:continue
        match=re.fullmatch(r'item\.(0|[1-9][0-9]{0,2})\.([a-z_]+)',key)
        if not match or match[2]not in item_fields:raise documents.Invalid('form','Kolom formulir tidak dikenal.')
        rows.setdefault(int(match[1]),{})[match[2]]=value
    if item_fields and(not rows or sorted(rows)!=list(range(len(rows)))or len(rows)>max_items or any(set(row)!=set(item_fields)for row in rows.values())):
        raise documents.Invalid('item','Periksa kelengkapan rincian barang atau unit.')
    for field in('company','permintaan','event'):documents.ident(values[field],field)
    if values['asal']:documents.ident(values['asal'],'asal')
    if values['fingerprint']and not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):raise documents.Invalid('fingerprint','Identitas pratinjau tidak sah.')
    return {**{k:values[k]for k in fixed},'items':[rows[n]for n in sorted(rows)]}


def finance_data(values,action):
    if action not in FINANCE_FIELDS:raise documents.Invalid('aksi','Tindakan tidak tersedia.')
    payload={k:values[k].strip()for k in FINANCE_FIELDS[action]}
    for key in('tanggal','tanggal_tagihan'):
        if key in payload:payload[key]=parse_day(payload[key]).isoformat()
    if 'jumlah'in payload:
        number=nilai_minor(payload['jumlah'].replace(',','.'))
        if not 1<=number<=100000000000000:raise documents.Invalid('jumlah','Isi nominal positif maksimal batas jurnal.')
        payload['jumlah']=str(number)
    if action=='akui':
        if any(x['akun_aset']in(values['akun_dp'],values['akun_utang'])for x in values['items']):
            raise documents.Invalid('akun_aset','Akun aset setiap barang harus berbeda dari akun uang muka dan akun utang. Isian tetap; pilih akun aset yang sesuai.')
        rows=[];has_tax=False
        for index,x in enumerate(values['items']):
            mode=x.get('mode_pajak','tanpa_pajak');tax=x.get('pajak_id','');treatment=x.get('kredit_ppn','')
            if mode=='tanpa_pajak':
                if tax or treatment:raise documents.Invalid('item.'+str(index)+'.mode_pajak','Barang '+str(index+1)+': item tanpa PPN tidak membawa katalog atau pencatatan pajak. Isian tetap.')
            elif mode in('termasuk','belum_termasuk'):
                documents.ident(tax,'item.'+str(index)+'.pajak_id')
                if treatment not in('masukan','aset'):raise documents.Invalid('item.'+str(index)+'.kredit_ppn','Barang '+str(index+1)+': pilih PPN Masukan atau tambahkan PPN ke nilai aset. Isian tetap.')
                has_tax=True
            else:raise documents.Invalid('item.'+str(index)+'.mode_pajak','Pilih mode PPN barang yang tersedia.')
            rows.append(dict(id=str(UUID(x['id'])),harga=x['harga'].replace(',','.'),akun_aset=x['akun_aset'],mode_pajak=mode,pajak_id=tax,kredit_ppn=treatment))
        if has_tax:
            if values.get('konfirmasi_ppn')!='belum_dicatat':raise documents.Invalid('konfirmasi_ppn','Konfirmasikan PPN faktur ini belum dibukukan, termasuk pada DP atau termin sebelumnya. Isian tetap.')
            if payload['tanggal']!=payload['tanggal_tagihan']:raise documents.Invalid('tanggal_tagihan','Untuk PPN, tanggal faktur dan pengakuan saat ini harus sama. Pertahankan tanggal sebenarnya; transaksi belum disimpan.')
            payload.update(scope_pajak='ppn_aset66',konfirmasi_ppn='belum_dicatat',biaya='0',bunga='0',item=rows)
        else:
            payload.update(scope_pajak='tanpa_ppn_biaya_bunga',biaya='0',bunga='0',item=[{key:x[key]for key in('id','harga','akun_aset')}for x in rows])
    return payload


def preview(conn,ident,values,action,payload):
    account_defaults.validate_asset_preview(conn,values['company'],action,payload,document=ident)
    check_tax_gate(conn,payload)
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.pratinjau_keuangan_pembelian65(%s,%s,%s,%s,%s)s)x",(ident,UUID(values['event']),action,Jsonb(payload),UUID(values['asal'])if values['asal']else None)).fetchone()


def store(conn,ident,values,action,payload):
    check_tax_gate(conn,payload)
    return conn.execute('SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',(ident,UUID(values['event']),UUID(values['permintaan']),action,Jsonb(payload),UUID(values['asal'])if values['asal']else None,values['fingerprint'])).fetchone()[0]


def receipt_data(values):
    if values['penguasaan']!='terverifikasi':raise documents.Invalid('penguasaan','Konfirmasikan penerimaan dan penguasaan berdasarkan bukti.')
    return dict(tanggal=parse_day(values['tanggal']).isoformat(),tanggal_penguasaan=parse_day(values['tanggal_penguasaan']).isoformat(),
      nomor_bukti=values['nomor_bukti'].strip(),referensi=values['referensi'].strip(),penguasaan=values['penguasaan'],
      unit=[dict(id=str(UUID(x['id'])),item=str(UUID(x['item'])),jumlah=x['jumlah'].replace(',','.'),serial=x['serial'].strip(),lokasi=x['lokasi'].strip())for x in values['items']])


def receipt_store(conn,ident,record,values,payload):
    revision=int(values['revisi_penerimaan']);doc_revision=int(values['revisi_dokumen'])
    if not 0<=revision<2147483647 or not 1<=doc_revision<2147483647:raise documents.Invalid('revisi','Revisi penerimaan tidak sah.')
    if values['tindakan_penerimaan']not in('catat','ubah','batal'):raise documents.Invalid('penerimaan','Tindakan penerimaan tidak sah.')
    return conn.execute('SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',(ident,UUID(values['event']),UUID(values['permintaan']),doc_revision,revision,values['tindakan_penerimaan'],Jsonb(payload))).fetchone()[0]


def known_fingerprint(conn,ident,actor,values,action,payload):
    """Recover the original request fingerprint before computing a new preview.

    A lost response must not turn an identical nonce into a different payload
    merely because the first transaction already changed the balance.
    """
    key=UUID(values['permintaan']);event=UUID(values['event']);source=values['asal']or None
    row=conn.execute('SELECT id,pengguna_id,payload FROM lajur.peristiwa_pembelian_aset65 WHERE permintaan_id=%s',(key,)).fetchone()
    if row:
        expected=dict(dokumen=str(ident),event=str(event),aksi=action,isian=payload,asal=source,kontrak=65)
    else:
        row=conn.execute('SELECT id,pengguna_id,payload FROM lajur.pembayaran_pembelian WHERE permintaan_id=%s',(key,)).fetchone()
        if not row:return None
        expected=dict(id=str(event),tagihan=str(ident),tanggal=payload.get('tanggal')if action=='bayar'else None,
          akun_kas=payload.get('akun_kas')if action=='bayar'else None,jumlah=int(payload['jumlah'])if action=='bayar'else None,
          referensi=payload['bukti'].strip(),asal=source)
    body=dict(row[2]);stored=body.pop('fingerprint',None)
    if str(row[0])!=str(event)or str(row[1])!=str(actor)or body!=expected or stored is None or(values['fingerprint']and values['fingerprint']!=stored):
        raise documents.Invalid('permintaan','Permintaan sudah dipakai untuk isian atau pengguna berbeda. Pertahankan hasil asli.')
    return stored



def resolve_fingerprint(conn,ident,actor,values,action,payload,*,refresh=False):
    """Recover an exact committed request across both successful and rejected previews."""
    import psycopg
    known=known_fingerprint(conn,ident,actor,values,action,payload)
    if known is not None:return None,known
    if values['fingerprint']and not refresh:return None,values['fingerprint']
    try:
        # The savepoint must roll back a failed SQL preview before reading a receipt.
        with conn.transaction():snapshot,fingerprint=preview(conn,ident,values,action,payload)
    except(psycopg.Error,default_errors.DefaultAccountError):
        known=known_fingerprint(conn,ident,actor,values,action,payload)
        if known is None:raise
        return None,known
    known=known_fingerprint(conn,ident,actor,values,action,payload)
    return snapshot,fingerprint if known is None else known


def dp_choices(conn,ident,*,q='',page=1,selected=''):
    from .kas_bank import rupiah
    if type(q)is not str or len(q)>160 or type(page)is not int or not 1<=page<=10000:raise documents.Invalid('dp_sumber','Pencarian DP tidak sah.')
    if not conn.execute('SELECT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE id=%s)',(ident,)).fetchone()[0]:raise documents.Invalid('dokumen','Dokumen tidak ditemukan.')
    base="""WITH available AS(SELECT e.id,e.bisnis,e.tanggal,e.jumlah-coalesce((SELECT sum(a.jumlah)FROM lajur.peristiwa_pembelian_aset65 a WHERE(a.perusahaan_id,a.dp_id,a.jenis)=(e.perusahaan_id,e.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(a.perusahaan_id,a.id))),0)remaining,
     NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id))active
     FROM lajur.peristiwa_pembelian_aset65 e WHERE e.dokumen_id=%s AND e.jenis='dp')"""
    rows=conn.execute(base+" SELECT id,bisnis,remaining,active FROM available WHERE active AND remaining>0 AND strpos(lower(bisnis),lower(%s))>0 ORDER BY tanggal DESC,id LIMIT 21 OFFSET %s",(ident,q,(page-1)*20)).fetchall()
    chosen={str(i):dict(value=str(i),label=reference+' · '+rupiah(int(remaining))+' tersedia')for i,reference,remaining,active in rows[:20]}
    if selected and selected not in chosen:
        ident_source=UUID(selected)
        row=conn.execute(base+' SELECT id,bisnis,remaining,active FROM available WHERE id=%s',(ident,ident_source)).fetchone()
        if row:chosen[str(row[0])]=dict(value=str(row[0]),label=row[1]+' · '+(rupiah(int(row[2]))+' tersedia'if row[3]else'dibatalkan'))
    return dict(items=list(chosen.values()),more=len(rows)>20,page=page)


def reversal_source(conn,ident,event):
    row=conn.execute('SELECT jenis,tanggal,jumlah,bisnis FROM lajur.peristiwa_pembelian_aset65 WHERE(dokumen_id,id)=(%s,%s)',(ident,event)).fetchone()
    if not row:row=conn.execute('SELECT jenis,tanggal,jumlah,referensi FROM lajur.pembayaran_pembelian WHERE(tagihan_id,id)=(%s,%s)',(ident,event)).fetchone()
    if not row:raise documents.Invalid('asal','Kejadian sumber tidak ditemukan pada dokumen ini.')
    action,day,amount,reference=row
    return dict(label={'dp':'DP pemasok','akui':'Pengakuan Tagihan','alokasi':'Alokasi DP','bayar':'Pembayaran','balik':'Pembalik'}.get(action,'Kejadian'),date=day,amount=amount,reference=reference)


def finance_envelope(data,action):
    if action!='akui':return envelope(data,FINANCE_FIELDS[action])
    from starlette.datastructures import FormData
    pairs=list(data.multi_items())
    if not any(k=='konfirmasi_ppn'for k,v in pairs):pairs.append(('konfirmasi_ppn',''))
    extended=any(k.endswith('.mode_pajak')or k.endswith('.pajak_id')or k.endswith('.kredit_ppn')for k,v in pairs)
    fields=('id','harga','akun_aset')+(('mode_pajak','pajak_id','kredit_ppn')if extended else())
    values=envelope(FormData(pairs),(*FINANCE_FIELDS[action],'konfirmasi_ppn'),item_fields=fields)
    for row in values['items']:
        for key,value in(('mode_pajak','tanpa_pajak'),('pajak_id',''),('kredit_ppn','')):row.setdefault(key,value)
    return values


def tax_ready(conn):
    from . import aset_gate62,pembelian_ppn60_gate
    return pembelian_ppn60_gate.configured()and aset_gate62.installed(conn)and aset_gate62.ready(conn)


def check_tax_gate(conn,payload):
    if payload.get('scope_pajak')=='ppn_aset66'and not tax_ready(conn):
        raise documents.Invalid('pajak','PPN Pembelian Aset belum aktif atau belum siap. Tidak ada transaksi disimpan; isian tetap.')


def tax_choices(conn,*,q='',page=1):
    if type(q)is not str or len(q)>160 or type(page)is not int or not 1<=page<=10000:raise documents.Invalid('pajak','Pencarian pajak tidak sah.')
    rows=conn.execute("SELECT id,kode,nama FROM lajur.pajak WHERE arah='beli'AND aktif AND(strpos(lower(kode),lower(%s))>0 OR strpos(lower(nama),lower(%s))>0)ORDER BY kode,id LIMIT 21 OFFSET %s",(q,q,(page-1)*20)).fetchall()
    return dict(items=[dict(value=str(i),label=code+' · '+name)for i,code,name in rows[:20]],more=len(rows)>20,page=page)
