"""Goods received-and-invoiced purchases. Server owns posting, stock and AP."""
from . import saldo_awal as stock,persediaan
from .isian_persediaan import baca_form
IsianTidakValid=stock.IsianTidakValid
MAX_ITEMS=stock.MAX_ITEMS
FIELDS=('csrf','company','permintaan','asal','gudang','pemasok','tanggal','tanggal_faktur','jatuh_tempo','nomor_faktur','akun_utang','referensi','fingerprint')
ITEM_FIELDS=stock.ITEM_FIELDS
money=stock.money
text_number=stock.text_number
today=stock.today


def form_values(data):
    # 13 header +20*4 item +aksi =94 successful controls, under the existing96 cap.
    # Tax/withholding/shipping/price fields are rejected rather than silently ignored.
    return baca_form(data,FIELDS,ITEM_FIELDS,MAX_ITEMS,IsianTidakValid,preserve_raw=('nomor_faktur',))


def _day(value,label):
    try:return stock.day(value)
    except IsianTidakValid:raise IsianTidakValid(label+' harus berupa tanggal DD-MM-YYYY yang valid.') from None


def parameters(values):
    original=stock.uuid(values['asal'],'sumber koreksi') if values['asal'] else None
    warehouse=stock.uuid(values['gudang'],'gudang');supplier=stock.uuid(values['pemasok'],'pemasok')
    when=_day(values['tanggal'],'Tanggal transaksi');invoice=_day(values['tanggal_faktur'],'Tanggal faktur pemasok')
    due=_day(values['jatuh_tempo'],'Jatuh tempo') if values['jatuh_tempo'] else None
    if invoice>when:raise IsianTidakValid('Tahap ini hanya untuk tagihan yang sudah tersedia saat barang diterima; tanggal faktur tidak boleh sesudah tanggal transaksi.')
    if due is not None and due<invoice:raise IsianTidakValid('Jatuh tempo tidak boleh sebelum tanggal faktur pemasok.')
    number=values['nomor_faktur'];ref=values['referensi'];account=values['akun_utang']
    if not number.strip() or len(number)>120 or any(ord(c)<32 or 127<=ord(c)<=159 for c in number):raise IsianTidakValid('Isi nomor faktur pemasok maksimal120 karakter tanpa karakter kontrol.')
    if len(ref)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in ref):raise IsianTidakValid('Referensi maksimal240 karakter tanpa karakter kontrol.')
    if not persediaan.KODE_AKUN.fullmatch(account):raise IsianTidakValid('Pilih akun utang pemasok secara eksplisit.')
    # Reuse item/quantity/total-value boundaries, never opening account/posting policy.
    items=stock.item_parameters(values['items'])
    return original,warehouse,supplier,when,invoice,due,number,account,ref,items
