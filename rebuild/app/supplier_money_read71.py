"""Read-only compatibility with the sealed supplier-money71 façade.

Application roles never call the private payment union. Report positions are
materialized once per query; one-invoice requests remain filtered on the server.
This module never posts, retries or reverses a financial transaction.
"""
from datetime import date,datetime
from uuid import UUID
import re
from psycopg.types.json import Jsonb

ROOT='/pembelian/penyelesaian/uangsupplier/dokumen/'

def installed(conn):
    from . import supplier_money_startup71 as spec
    return spec.installed(conn)

# Trusted SQL fragments only. No field/operation/identifier comes from an HTTP
# query. The existing authorized69 reader checks current principal and company.
_POSITION_PREFIX="""SELECT x.document_id,
 (x.paid_minor::numeric+coalesce(x.allocated_minor::numeric,0)) paid,x.history_count,x.original_count
 FROM jsonb_to_recordset(lajur.baca_penyelesaian_pembelian69('payment_position71',
 jsonb_build_object('company_id',(SELECT perusahaan_id::text FROM lajur.konteks()),
 'id',"""
_POSITION_SUFFIX=""",'document_kind',NULL,'account_kind',NULL,'selected',NULL,'q','',
 'page',1,'per_page',20,'as_of',"""
_POSITION_END="""))->'items')AS x(document_id uuid,paid_minor text,allocated_minor text,history_count bigint,original_count bigint)"""
# AP settlement includes allocated DP; cash/history readers below stay cash-only.
# Missing allocated_minor preserves the pre77 facade contract on old schemas.
REPORT_POSITION_SQL="""SELECT x.document_id,
 (x.paid_minor::numeric+coalesce(x.allocated_minor::numeric,0)) paid,
 x.history_count,x.original_count
 FROM jsonb_to_recordset(lajur.baca_penyelesaian_pembelian69('payment_position71',
 jsonb_build_object('company_id',(SELECT perusahaan_id::text FROM lajur.konteks()),
 'id',NULL,'document_kind',NULL,'account_kind',NULL,'selected',NULL,'q','',
 'page',1,'per_page',20,'as_of',%s::date))->'items')
 AS x(document_id uuid,paid_minor text,allocated_minor text,history_count bigint,original_count bigint)"""
INVOICE_PAID_SQL="coalesce((SELECT x.paid FROM("+_POSITION_PREFIX+'h.id'+_POSITION_SUFFIX+"(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date"+_POSITION_END+")x WHERE x.document_id=h.id),0)"

def _minor(value):
    if type(value)is not str or not re.fullmatch(r'0|[1-9][0-9]{0,14}',value)or int(value)>100000000000000:
        raise ValueError('Nominal pembaca pembayaran tidak sah.')
    return int(value)

def _count(value):
    if type(value)is not int or value<0:raise ValueError('Jumlah histori pembayaran tidak sah.')
    return value

def _company(conn):
    row=conn.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()
    if not row or len(row)!=1:raise ValueError('Konteks perusahaan tidak tersedia.')
    return str(UUID(str(row[0])))

def _query(company,ident,*,page=1,size=20,cutoff=None):
    if type(page)is not int or not 1<=page<=100000 or size not in(10,20,50,100):
        raise ValueError('Halaman pembayaran tidak sah.')
    return dict(company_id=company,id=str(UUID(str(ident)))if ident is not None else None,
      document_kind=None,account_kind=None,selected=None,q='',page=page,per_page=size,
      as_of=cutoff.isoformat()if cutoff is not None else None)

def position(conn,ident,*,cutoff):
    if type(cutoff)is not date:raise ValueError('Tanggal posisi pembayaran tidak sah.')
    query=_query(_company(conn),ident,cutoff=cutoff)
    data=conn.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('payment_position71',Jsonb(query))).fetchone()[0]
    if not isinstance(data,dict)or data.get('as_of')!=cutoff.isoformat()or not isinstance(data.get('items'),list)or len(data['items'])>1:
        raise ValueError('Posisi pembayaran belum dapat diverifikasi.')
    if not data['items']:return dict(paid=0,allocated=0,settled=0,history_count=0,original_count=0)
    row=data['items'][0]
    if str(UUID(str(row.get('document_id'))))!=str(UUID(str(ident))):raise ValueError('Sumber posisi pembayaran berubah.')
    paid=_minor(row['paid_minor']);allocated=_minor(row.get('allocated_minor','0'))
    return dict(paid=paid,allocated=allocated,settled=paid+allocated,
      history_count=_count(row['history_count']),original_count=_count(row['original_count']))

def _parent(value):
    if value is None:return None
    if not isinstance(value,dict):raise ValueError('Tautan pembayaran gabungan tidak sah.')
    ident=str(UUID(str(value.get('document_id'))));expected=ROOT+ident
    if value.get('detail_path')!=expected or type(value.get('number'))is not str or not 1<=len(value['number'])<=64:
        raise ValueError('Tautan pembayaran gabungan tidak sah.')
    return dict(document_id=ident,number=value['number'],detail_path=expected)

def _single(value):
    if value is None:return None
    if not isinstance(value,dict):raise ValueError('Identitas pembayaran tunggal tidak sah.')
    ident=str(UUID(str(value.get('document_id'))));expected=ROOT+ident
    if value.get('detail_path')!=expected or type(value.get('revision'))is not int or not 1<=value['revision']<=1000000:
        raise ValueError('Tautan atau versi pembayaran tunggal tidak sah.')
    if value.get('status')not in('active','corrected','deleted')or any(type(value.get(k))is not bool for k in('can_update','can_delete')):
        raise ValueError('Aksi pembayaran tunggal belum terverifikasi.')
    reason=value.get('hold_reason')
    if reason is not None and(type(reason)is not str or len(reason)>480 or any(ord(c)<32 for c in reason)):
        raise ValueError('Alasan pembatasan pembayaran tidak sah.')
    if value['status']!='active'and(value['can_update']or value['can_delete']):raise ValueError('Histori pembayaran tidak boleh diubah.')
    return dict(document_id=ident,revision=value['revision'],detail_path=expected,status=value['status'],can_update=value['can_update'],can_delete=value['can_delete'],hold_reason=reason)


def history(conn,ident,*,page=1,size=20):
    query=_query(_company(conn),ident,page=page,size=size)
    data=conn.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('payments_compat71',Jsonb(query))).fetchone()[0]
    if not isinstance(data,dict)or not isinstance(data.get('items'),list)or len(data['items'])>size*2:
        raise ValueError('Riwayat pembayaran belum dapat diverifikasi.')
    pagination=data.get('pagination',{})
    if pagination.get('page')!=page or pagination.get('per_page')!=size or type(pagination.get('more'))is not bool:
        raise ValueError('Halaman riwayat pembayaran berubah.')
    _count(pagination.get('total'))
    rows=[];groups={};actions={};singles={};seen=set()
    for item in data['items']:
        rid=UUID(item['id']);source=UUID(item['source_id'])if item['source_id']is not None else None
        if rid in seen or item['kind']not in('payment','reversal'):raise ValueError('Identitas riwayat pembayaran berulang.')
        seen.add(rid)
        amount=_minor(item['amount_minor'])
        if not amount:raise ValueError('Nominal riwayat pembayaran tidak sah.')
        cash=item['cash']
        if not isinstance(cash,dict)or type(cash.get('value'))is not str or type(cash.get('label'))is not str:
            raise ValueError('Rekening pembayaran tidak sah.')
        recorded=item.get('recorded_at')
        if not isinstance(recorded,str):raise ValueError('Waktu histori pembayaran tidak tersedia.')
        created=datetime.fromisoformat(recorded.replace('Z','+00:00'))
        if created.tzinfo is None:raise ValueError('Zona waktu histori pembayaran tidak tersedia.')
        parent=_parent(item.get('parent'));single=_single(item.get('single'))
        if parent and single:raise ValueError('Pembayaran tidak boleh mempunyai dua pemilik.')
        if single:singles[str(rid)]=single
        if type(item.get('can_delete'))is not bool:raise ValueError('Aksi pembayaran belum terverifikasi.')
        if parent and item['can_delete']:raise ValueError('Child pembayaran gabungan tidak boleh dihapus terpisah.')
        row=(rid,source,'bayar'if item['kind']=='payment'else'balik',date.fromisoformat(item['date']),amount,
          cash['value'],cash['label'],UUID(item['journal_id']),item['reference'],created)
        rows.append(row);actions[str(rid)]=dict(can_delete=item['can_delete'],hold_reason=item.get('hold_reason'))
        if parent:groups[str(rid)]=parent
    return dict(rows=rows,groups=groups,actions=actions,singles=singles,more=pagination['more'],total=pagination['total'])

def state(conn,invoice,*,page=1,size=20,include_history=True):
    from . import pembelian_barang as purchase
    paid=position(conn,invoice['id'],cutoff=purchase.today())
    history_data=history(conn,invoice['id'],page=page,size=size)if include_history and paid['history_count']else dict(rows=[],groups={},actions={},more=paid['original_count']>page*size,total=paid['original_count'])
    remaining=invoice.get('remaining_at_read',invoice['total']-paid['settled'])
    settled=invoice['total']-remaining
    if remaining<0 or settled<paid['settled']or settled>invoice['total']:
        raise ValueError('Saldo pembayaran dan alokasi DP tidak dapat direkonsiliasi.')
    return dict(paid=paid['paid'],settled=settled,allocated=settled-paid['paid'],remaining=remaining,
      history=history_data['rows'],groups=history_data['groups'],payment_actions=history_data['actions'],singles=history_data.get('singles',{}),
      has_history=paid['history_count']>0,installed=True,page=page,more=history_data['more'])
