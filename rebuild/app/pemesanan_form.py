"""Order adapter around the single strict commercial form parser."""
from copy import deepcopy
from starlette.datastructures import FormData
from . import penawaran_form as commercial, pemesanan as domain
CONTROL=commercial.CONTROL|{'asal_penawaran'}
HEADER=commercial.HEADER

def initial(active,request,record=None):
    values=commercial.initial(active,request,record)
    values['raw']=deepcopy(values['raw'])
    values['status']='open'
    source=(record or {}).get('snapshot',{}).get('asal_penawaran') or (record or {}).get('asal_penawaran')
    values['asal_penawaran']=str(source.get('id','')) if isinstance(source,dict) else str(source or '')
    if isinstance(source,dict):values['sumber']=source
    return values

def parse(data):
    pairs=list(data.multi_items())
    if len(pairs)>500:
        raise domain.Invalid('dokumen','Formulir Pemesanan melebihi batas isian.')
    origins=[value for key,value in pairs if key=='asal_penawaran']
    statuses=[value for key,value in pairs if key=='status']
    if len(origins)!=1 or type(origins[0]) is not str:
        raise domain.Invalid('asal_penawaran','Sumber penawaran tidak sah atau berulang.')
    source=domain.ident(origins[0],'asal_penawaran',optional=True)
    if statuses!=['open']:
        raise domain.Invalid('status','Status Pemesanan ditentukan oleh pemenuhan pengiriman.')
    # Commercial parser still validates every original control/item and duplicate key.
    adapted=FormData([(key,'draf' if key=='status' else value) for key,value in pairs if key!='asal_penawaran'])
    try:values=commercial.parse(adapted)
    except domain.Invalid as exc:
        raise domain.Invalid(exc.field,str(exc).replace('Penawaran','Pemesanan')) from None
    values['status']='open';values['asal_penawaran']=source
    return values
