"""Extend payment27 in place with typed invoice sources; never create a parallel writer."""
from pathlib import Path
import hashlib
from aset64_source import definition, once
ROOT = Path(__file__).resolve().parents[1]
PIN27 = '7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'


def source():
    p, = (ROOT / 'migrations').glob('0027_*.sql')
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PIN27
    return raw.decode()


def replacements():
    old = source()
    snapshot = definition(old, '_snapshot_pembayaran27')
    snapshot = once(snapshot, 'h lajur.pembelian_barang_stok%ROWTYPE;', 'h record;')
    begin = ' SELECT * INTO h FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_tagihan);'
    end = " mode:=CASE WHEN p_asal IS NULL THEN 'bayar' ELSE 'balik' END;"
    start = snapshot.index(begin); stop = snapshot.index(end, start)
    snapshot = snapshot[:start] + ' SELECT * INTO STRICT h FROM lajur._sumber_tagihan_pembelian65(t,p_tagihan);\n' + snapshot[stop:]
    begin = " SELECT coalesce(sum(CASE WHEN jenis='bayar' THEN jumlah::numeric ELSE -jumlah::numeric END),0),"
    end = ' AND id<>p_id;'
    start = snapshot.index(begin); stop = snapshot.index(end, start) + len(end)
    snapshot = snapshot[:start] + ' SELECT dibayar,histori,jumlah_histori INTO paid,history,history_count FROM lajur._saldo_pembayaran_pembelian65(t,h.id,p_id);' + snapshot[stop:]
    snapshot = once(snapshot, 'IF paid<0 OR paid>h.total THEN', 'IF paid<0 OR paid>h.total-h.alokasi_dp THEN')
    snapshot = once(snapshot, 'after_paid>h.total THEN', 'after_paid>h.total-h.alokasi_dp THEN')
    snapshot = once(snapshot, "'sisa_sebelum',h.total-paid,'sisa_sesudah',h.total-after_paid,", "'sisa_sebelum',h.total-h.alokasi_dp-paid,'sisa_sesudah',h.total-h.alokasi_dp-after_paid,")
    snapshot = once(snapshot, "'periode',periods,'histori_sha256',history,'histori_jumlah',history_count);", "'periode',periods,'histori_sha256',history,'histori_jumlah',history_count)\n ||CASE WHEN h.snapshot?'sumber_tagihan65'THEN jsonb_build_object('sumber_tagihan',h.snapshot->'sumber_tagihan65','alokasi_dp',h.alokasi_dp)ELSE'{}'::jsonb END;")
    writer = definition(old, '_simpan_pembayaran27')
    anchor = ' PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],array_remove(ARRAY[p_tagihan,p_asal],NULL));'
    writer = once(writer, anchor, ' PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,p_tagihan);\n' + anchor)
    writer = once(writer, ' SELECT akun_utang INTO STRICT ap FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_tagihan);',
                  ' SELECT akun_utang INTO STRICT ap FROM lajur._sumber_tagihan_pembelian65(t,p_tagihan);')
    return {'_snapshot_pembayaran27(uuid,uuid,date,text,bigint,text,uuid)': snapshot,
            '_simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)': writer}


def render():
    return (ROOT/'qa/pembelian_barang_baru/tagihan65.sql').read_text() + '\n\n'.join(replacements().values())
