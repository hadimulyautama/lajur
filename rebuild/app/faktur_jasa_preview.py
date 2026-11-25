"""Dated, read-only invoice amounts; posting revalidates in the canonical SQL writer."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from uuid import UUID

MAX_MINOR=100000000000000


class PratinjauFakturTidakValid(ValueError):
    """Safe operator guidance, without raw catalogue or database error details."""


def estimate(conn, saved, when):
    """Read-only estimate from the same dated catalogue; SQL posting revalidates under locks."""
    ids=[UUID(i['versi_ppn']) for i in saved if i.get('mode_ppn','tanpa')!='tanpa']
    records = conn.execute("""
      SELECT v.id::text,v.tarif,v.pembilang,v.penyebut
      FROM lajur.versi_pajak v JOIN lajur.pajak p ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
      WHERE v.id=ANY(%s::uuid[]) AND p.aktif AND p.arah='jual'
        AND v.perlakuan IN ('terutang','nol') AND v.metode IN ('umum','nilai_lain')
        AND v.mulai<=%s AND (v.sampai IS NULL OR v.sampai>=%s)
        AND (v.sampai IS NOT NULL OR NOT EXISTS(SELECT FROM lajur.versi_pajak av
            WHERE (av.perusahaan_id,av.pajak_id)=(v.perusahaan_id,v.pajak_id) AND av.mulai>v.mulai AND av.mulai<=%s))
        AND (v.tarif=0 OR EXISTS(SELECT FROM lajur.rekening r
            WHERE (r.perusahaan_id,r.kode)=(v.perusahaan_id,v.akun) AND r.aktif AND r.kategori='liabilitas'
              AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE
                  (ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode) AND ch.aktif)))
    """,(ids,when,when,when)).fetchall() if ids else []
    rates={i:Fraction(rate)*numerator/(100*denominator) for i,rate,numerator,denominator in records}
    if len(rates)!=len(records) or any(i.get('versi_ppn') not in rates for i in saved if i.get('mode_ppn','tanpa')!='tanpa'):
        raise PratinjauFakturTidakValid('Periksa versi PPN yang efektif dan akun PPN Keluaran.')
    def rounded(v):
        return int(v+Fraction(1,2))
    base=tax=0
    for number,item in enumerate(saved,1):
        try:
            quantity=Fraction(Decimal(item['qty']))
            price=Fraction(Decimal(item['harga']))
        except (ValueError,InvalidOperation,OverflowError):
            raise PratinjauFakturTidakValid(f'Item {number}: jumlah atau harga tidak valid.') from None
        if quantity<0 or price<0:
            raise PratinjauFakturTidakValid(f'Item {number}: jumlah dan harga tidak boleh negatif.')
        amount=rounded(quantity*price*100)
        if amount<1:
            raise PratinjauFakturTidakValid(f'Item {number}: nilai setelah pembulatan minimal Rp0,01.')
        if amount>MAX_MINOR:
            raise PratinjauFakturTidakValid(f'Item {number}: nilai melebihi batas faktur.')
        mode=item.get('mode_ppn','tanpa')
        ratio=rates.get(item.get('versi_ppn'),Fraction(0))
        if not 0<=ratio<=1:
            raise PratinjauFakturTidakValid(f'Item {number}: rasio PPN tidak didukung.')
        charge=rounded(amount*ratio/(1+ratio)) if mode=='termasuk' else rounded(amount*ratio)
        net=amount-charge if mode=='termasuk' else amount
        if net<1:
            raise PratinjauFakturTidakValid(f'Item {number}: nilai sebelum PPN setelah pembulatan minimal Rp0,01.')
        base+=net
        tax+=charge
    if not 0<base+tax<=MAX_MINOR:
        raise PratinjauFakturTidakValid('Total faktur harus positif dan tidak melebihi Rp1.000.000.000.000,00.')
    return base,tax
