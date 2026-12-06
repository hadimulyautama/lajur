"""Sales orders share commercial fields; fulfilment is not a manual status."""
import os
from .penawaran import (MAX_ITEMS, HEADER, ITEM, Invalid, text, ident, number,
                         normalized_number, normalize_input as _normalize)
BASE='/penjualan/pemesanan'
STATES={'open':'Open'}
def enabled():return os.environ.get('LAJUR_PEMESANAN_ENABLED')=='1'
def normalize_input(raw):
    try:return _normalize(raw)
    except Invalid as exc:raise Invalid(exc.field,str(exc).replace('Penawaran','Pemesanan'))from None
