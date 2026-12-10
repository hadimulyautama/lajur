"""Exact72 readiness, not release authorization or a migration installer.

Source, native AFTER catalogue/System/core metadata and predecessor deltas stay
unsealed until the final source/pin and recovery receipts agree. Never learn
expected values from a request, environment or live DB.
"""
import hashlib
import re

from . import supplier_money_startup71 as prior

VERSION = '0072_lot_fisik'
PRIOR_MIGRATION_SHA = 'e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
MIGRATION_SHA = '12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
# Required native complete-install/recovery metadata, not the source pin map.
EXPECTED = '6449548b27346d5570ba8b51fca549b2b23ff869fa0cf9f71b1ab7ea9900069f'
SYSTEM_AFTER = '97c06af4419abf47425a6a51ecc612b5ad62142d2a381e946079ded79e6e8cda'
CORE_AFTER = 'd44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE = {'46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'ba6ce9d7e3ec5cd7ac5402621dea8a190f8010d9a24d4853d4c6dbf4ccf028fc', '4b7f1f10848b8220e3b3db2d13c61dd14f2762a0705e577a6eac67c97c03e650': '0f304eeaedeabe6b3b65f062527bc43db7f945a4a9ac7cd8c6b00746d8d83182', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '98eb393459f2f376e91c9badb03aa735a677a5d2eb7756b8d4b8e19053f6eaed', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '8edcfdc49a75c963167aec292affd1c00e920a446e525548b7b0d3e040fd2c9f', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '115f39ff162cfab56a69ebb915618015d72d6843657eb242d0710ab8d5457ae5', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'a033444c24e70886c1bed0adbf5b5cd9f90c9d28a66e95afbe763bdbf55a1ac2', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '1eeafc27c3138a3207fdc0063f01c7d407f7d675fe8427cabe72999dd46fe3f0', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '8379f4238bb23bc2061c7ff8dd2d7e71eac3dfc2e2b002b9a5477f626ab69b0d', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '1c0810bad7883dd7cbc6e5f0dbd6cabb99285ba1507511d3663ca354c8fe657a', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '7d0af33deaf889f58ea6c716065a532ff05c31a1ec7c1a376f712b3c9f2ac3ca', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '8690b8232c44a99a75f8f7580d71de064a9924d91f29221b030a0e1afe016a85', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '8b7a42fbe3b2140ddf595e1413494ba396a5f75747911886a445e905bdc4cf47', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'd023df80d42fa2168cac3a182ba096f0c4b54bf0e493affcea31607d862e4c93', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'df4abb0a942d44028e8c48c0342db02cc5884497995c2e1fa053afc5520dc3a8'}
PRIOR_AFTER = {'46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'f097afb7286de8c2a41804e6a9074769a78750463d730e37090e226b9ba5c76c', '4b7f1f10848b8220e3b3db2d13c61dd14f2762a0705e577a6eac67c97c03e650': 'f9faea0f4639a791234a66d4c97f2a8e18ac3c1fd17af221cca7cdda80c18628', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '08d5c4b07701662ec1a44dc6ac1a440459ef52649bb80841275894f786e473e3', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': 'f31855310eeba976c851cf23b7d2a718a5131b704a612a091513efe5a40d674a', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '2d096a2e0cc3b1d230605aedc10f25789ebcb8fca12c1c9d25c24ac02b2c046f', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '3f367660e67a0b5d838a41e065cd1248eb3536128113897272c2bbc73eef88a1', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '944d29101ac29f731e6e59cd7977d8bad4444f002ff320f49e0f93dc28d222f9', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '35e0349c5eb9f933f57d2a594a2dd99984fb71cb6b24f8035dff5a11281af3ea', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '201aef6d2920657fa2b715c9f6485f56624ab8b8a21307547cca1427eefcaeca', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '97c06af4419abf47425a6a51ecc612b5ad62142d2a381e946079ded79e6e8cda', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '07206016f4b6798ce9ce8aca7af797b24057a84820209c6e9e7fb8c4f80b217e', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '9b2748e7404acd6bb6fb64a6532c106aafcf9d375c31ffa0696ab47e554cbec7', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'fda708b4db5e90ad769cbd46f5f26e525d4250b94723adeaa93e87ceffb4a7fc', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '53e0640b060273484983f8e2423309f936c3df8ca513189bb7910fc8a52ae908'}

NEW_TABLES = (
    'kebijakan_lot72', 'peristiwa_lot72', 'lot_fisik72', 'baris_lot72',
    'dokumen_konversi_lot72', 'versi_konversi_lot72', 'antrean_lot72',
)
NEW_FUNCTIONS = (
    '_alias_permintaan_konversi_lot72', '_antre_sumber_lot72', '_asal_pilihan_lot72',
    '_basis_aktivasi_lot72', '_basis_cermin_lot72', '_basis_editor_konversi_lot72',
    '_basis_preview_lot72', '_benih_editor_konversi_lot72', '_biaya_bagian_lot72',
    '_bukti_aktivasi_lot72', '_bukti_antrean_lot72', '_bukti_baris_lot72',
    '_bukti_dokumen_konversi_lot72', '_bukti_saldo_cermin_lot72',
    '_bukti_sumber_kanonis_lot72', '_catat_aksi_konversi_lot72',
    '_cek_pin_sumber_lot72', '_cerminkan_lot72', '_hash_sumber_lot72',
    '_id_adaptor_lot72', '_id_event_kanonis_lot72', '_isian_konversi_lot72',
    '_item_sumber_lot72', '_jaga_pemilik_konversi_lot72', '_jumlah_lot72',
    '_kaki_sumber_lot72', '_konteks_editor_konversi_lot72', '_kontrak_lot72',
    '_kunci_data_perintah_lot72', '_kunci_urutan_lot72', '_mulai_catatan_lot72',
    '_nilai_lot72', '_perintah_konversi_lot72', '_perubahan_fisik_konversi_lot72',
    '_pilihan_aktual_preview_lot72', '_pilihan_konversi_lot72', '_pilihan_lot_dto72',
    '_pin_bersama_lot72', '_pin_instalasi_lot72', '_pin_sumber_lot72',
    '_rencana_bahan_lot72', '_rencana_hasil_lot72', '_rencana_perintah_lot72',
    '_ringkasan_dokumen_lot72', '_saldo_lot_fisik72', '_sebelum_sumber_lot72',
    '_selesaikan_antrean_lot72', '_sisa_asal_retur_lot72', '_saldo_dampak_konversi_lot72',
    '_status_permintaan_lot72', '_sumber_kanonis_lot72', 'baca_konversi_lot72',
    'batalkan_permintaan_konversi_lot72', 'pratinjau_konversi_lot72',
    'registri_lot_fisik72', 'simpan_konversi_lot72',
)
SHARED_TABLES = (
    'saldo_awal_stok', 'item_saldo_awal_stok', 'pembelian_barang_stok',
    'item_pembelian_barang_stok', 'transfer_stok', 'konversi_produk',
    'item_konversi_produk', 'koreksi_konversi_produk', 'nomor_transfer_stok',
    'nomor_konversi_produk', 'produk', 'produk_manufaktur',
    'audit_produk_manufaktur', 'konversi_satuan', 'satuan', 'gudang',
    'profil_persediaan', 'kebijakan_biaya_stok', 'dokumen_biaya_stok',
    'sumber_biaya_stok', 'alokasi_biaya_stok', 'nomor_biaya_stok',
    'dokumen_fisik_stok', 'peristiwa_stok', 'rekening', 'request_aset_kandidat',
    'faktur_barang_stok', 'item_faktur_barang_stok', 'peristiwa_penjualan47',
    'gerakan_penjualan47', 'item_tagihan_barang47', 'versi_pengiriman46',
    'item_retur_penjualan47',
)
SHARED_FUNCTIONS = (
    'simpan_saldo_awal', 'jaga_saldo_awal', '_catat_pembelian26',
    '_catat_balik_pembelian26', 'jaga_pembelian_barang26',
    '_catat_leg_penerimaan68', 'jaga_leg_penerimaan68', '_catat_transfer25',
    'jaga_transfer_stok', 'simpan_konversi30', '_catat_konversi33',
    '_basis_konversi30', '_hasil_konversi30', '_snapshot_konversi30',
    '_bukti_konversi30', '_snapshot_aksi_konversi33', '_dampak_konversi33',
    'simpan_aksi_konversi33', 'jaga_koreksi_konversi33',
    'simpan_faktur_barang31', 'jaga_faktur_barang31',
    '_catat_tagihan_fisik47', '_catat_koreksi_tagihan_fisik47',
    '_vektor_tagihan_fisik47', '_dokumen_tagihan_fisik47',
    'simpan_pengiriman46', 'jaga_pengiriman46', '_catat_retur_fisik47',
    '_catat_balik_retur_fisik47', '_vektor_retur_fisik47',
    'simpan_penyelesaian_pembelian69', 'jaga_bukti_penyelesaian69',
    '_valuasi_retur69', 'awal_manufaktur28', '_kunci_request_transfer25',
    'kunci_request_stok26', 'validasi_request_stok26',
    'kunci_dokumen_stok26', 'cek_identitas_stok26', 'cek_kunci_transfer',
    '_mulai_request_keuangan_aset62', '_kunci_request_aset62',
    'klaim_request_aset_kandidat', 'snapshot_barang_stok26',
    'konversi_jumlah_stok26', 'baris_manufaktur28',
    'snapshot_formula_manufaktur28', '_state_biaya29', '_pakai_biaya29',
    '_catat_biaya29', '_generasi_biaya29', 'jaga_dokumen_biaya29',
)
TABLES = tuple(dict.fromkeys(prior.TABLES + NEW_TABLES + SHARED_TABLES))
FUNCTIONS = tuple(dict.fromkeys(prior.FUNCTIONS + NEW_FUNCTIONS + SHARED_FUNCTIONS))
if any(re.fullmatch('[a-z_][a-z0-9_]*', x) is None for x in TABLES + FUNCTIONS):
    raise RuntimeError('Closed catalogue identifiers required')
CATALOG, _n = re.subn(
    r'c.relname IN\([^)]*\)',
    'c.relname IN(' + ','.join("'" + x + "'" for x in sorted(TABLES)) + ')',
    prior.CATALOG, count=1,
)
if _n != 1:
    raise RuntimeError('Exact71 table catalogue required')
CATALOG, _n = re.subn(
    r'p.proname IN\([^)]*\)',
    'p.proname IN(' + ','.join("'" + x + "'" for x in sorted(FUNCTIONS)) + ')',
    CATALOG, count=1,
)
if _n != 1:
    raise RuntimeError('Exact71 function catalogue required')

REGISTRY = 'SELECT lajur.registri_lot_fisik72()'
AVAILABLE = "SELECT to_regprocedure('lajur.registri_lot_fisik72()')IS NOT NULL"
COMPAT_REGISTRY = prior.REGISTRY
PRIOR_REGISTRY_SHA = hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT = (
    "SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
    "WHERE n.nspname='lajur'AND c.relname IN("
    + ','.join("'" + x + "'" for x in NEW_TABLES)
    + "))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
    "WHERE n.nspname='lajur'AND p.proname IN("
    + ','.join("'" + x + "'" for x in NEW_FUNCTIONS) + '))'
)
# pg_catalog only: app readiness must not gain SELECT on private marker tables.
# A marker-only incomplete install also invalidates the predecessor registry.
STARTUP_FOOTPRINT = FOOTPRINT


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def pinned():
    if not (
        prior.pinned() and prior.MIGRATION_SHA == PRIOR_MIGRATION_SHA
        and all(digest(v) for v in (MIGRATION_SHA, EXPECTED, SYSTEM_AFTER, CORE_AFTER))
        and type(PRIOR_BEFORE) is dict and type(PRIOR_AFTER) is dict
        and bool(PRIOR_BEFORE) and set(PRIOR_BEFORE) == set(PRIOR_AFTER)
    ):
        return False
    checks = list(prior.catalogue_checks())
    observed = {hashlib.sha256(q.encode()).hexdigest(): e for q, _, e in checks}
    return (
        len(observed) == len(checks) and PRIOR_REGISTRY_SHA not in PRIOR_BEFORE
        and observed.get(PRIOR_REGISTRY_SHA) == PRIOR_MIGRATION_SHA
        and all(digest(k) and digest(v) and observed.get(k) == v
                and digest(PRIOR_AFTER[k]) for k, v in PRIOR_BEFORE.items())
    )


def _presence(row):
    if type(row) is not tuple or len(row) != 1 or type(row[0]) is not bool:
        raise ValueError('Metadata konversi lot belum dapat diverifikasi.')
    return row[0]


def _matches(row, expected):
    return (type(row) is tuple and len(row) == 1
            and type(row[0]) is type(expected) and row[0] == expected)


def present(connection):
    return _presence(connection.execute(FOOTPRINT).fetchone())


def catalogue_checks():
    for query, params, expected in prior.catalogue_checks():
        key = hashlib.sha256(query.encode()).hexdigest()
        if key == PRIOR_REGISTRY_SHA:
            yield REGISTRY, None, MIGRATION_SHA
        else:
            yield query, params, PRIOR_AFTER.get(key, expected)
    # The old public registry must still return its exact71 compatibility hash.
    yield COMPAT_REGISTRY, None, PRIOR_MIGRATION_SHA
    yield CATALOG, None, EXPECTED


def ready(connection):
    if not pinned():
        return False
    from . import payment_correction_startup73 as successor
    if successor.present(connection):
        return successor.ready(connection)
    if not pinned() or not present(connection):
        return False
    if not _presence(connection.execute(AVAILABLE).fetchone()):
        return False
    return all(_matches(connection.execute(q, p).fetchone(), e)
               for q, p, e in catalogue_checks())


def installed(connection):
    if not present(connection):
        return False
    if not ready(connection):
        raise ValueError('Pembacaan konversi lot belum terverifikasi lengkap.')
    return True


async def async_ready(connection):
    if not pinned():
        return False
    from . import payment_correction_startup73 as successor
    if successor._presence(await (await connection.execute(successor.FOOTPRINT)).fetchone()):
        return await successor.async_ready(connection)
    if not pinned():
        return False
    if not _presence(await (await connection.execute(FOOTPRINT)).fetchone()):
        return False
    if not _presence(await (await connection.execute(AVAILABLE)).fetchone()):
        return False
    for query, params, expected in catalogue_checks():
        if not _matches(await (await connection.execute(query, params)).fetchone(), expected):
            return False
    return True


def expected_system_catalogue(connection):
    from . import payment_correction_startup73 as successor
    if successor.present(connection):
        return successor.expected_system_catalogue(connection)
    if not present(connection):
        return None
    if not ready(connection):
        raise ValueError('Metadata konversi lot belum terverifikasi lengkap.')
    return SYSTEM_AFTER
