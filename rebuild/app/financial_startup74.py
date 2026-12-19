"""Candidate successor74 contract. No activation or schema installation here."""
import hashlib,re
from . import payment_correction_startup73 as prior
VERSION='0074_inti_keuangan_retur_ppn'
PRIOR_MIGRATION_SHA=prior.MIGRATION_SHA
MIGRATION_SHA='71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206'
EXPECTED='4fe185ba07ffce79d51cb12cd0fc58de78969155ad33566388b57e897f51de5a'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
SYSTEM_AFTER=prior.SYSTEM_AFTER
PRIOR_BEFORE={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '5942b0c39910529384ddcf2fa9a74a04ad1537716163628f057ba614a4f8655b', '4b7f1f10848b8220e3b3db2d13c61dd14f2762a0705e577a6eac67c97c03e650': 'f9faea0f4639a791234a66d4c97f2a8e18ac3c1fd17af221cca7cdda80c18628', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '9b2748e7404acd6bb6fb64a6532c106aafcf9d375c31ffa0696ab47e554cbec7', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '1c2ae27fb82f370372da1d7c71f052774e2fb777990a00913805e1c4187590a0', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '6b6925a016ca64dce49031e8ba4c6164dd5c50b1fd2cbba6d2cbe3fa6e3d6bb9', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ca459826162f286738bce81b14db84bd4d82774bba7a33708bcfd35e3a2e1e1a', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '1f7bfa77158c907eee9b728f24039c19272990e9281cafcc2a0c05f575365f65', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '058cb05bbce5bf801f77d60a1c6f89dceda11ea69fc1222754cbb9b8ff67f62c', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '3e086147089293771c0aabe585ec9e6639ffa92000e93db73e2706c2abebfe6b', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'd6266c4270d9b29a1651ff4619865280cf97417959341e051a3191219d03f0e6', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '65aeedbcc1120d210fe9ce08fbc49ceb998c867042d60553b7b3ffebe9534b51', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '74177e541f3378fa505d28b276bb770dd24481080e85b1f212b123865a5cefd9', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': 'cc93551fd402094f89ce33923800100c992b5aec885c0599b28c4fff4cc862da', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '321d4a9a232a9ea1ed832f33d48d001f87c4d567331a7b906fa109ba5d01560a', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': '38b73905498a34dbac720c1c21a29125bc273ab08efe0f5ba1b0566ac20297a4'}
PRIOR_AFTER={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'f2bdead9246a7d329ee6ab5dd96ffdb7171d2db4898b901d63786cce2972d240', '4b7f1f10848b8220e3b3db2d13c61dd14f2762a0705e577a6eac67c97c03e650': '87e192a797fd36aeef81223211f15c32304bfd508ae445c3cf0ecf98b921ab7b', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': 'dcced91dff0b34eb8a48b5cc4883c829e5665868cba0c5719776896ca5b7890a', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'fc0595aa3579bb59c4d51a8567b5a0bfad2e9621e2c707d7eb8cd338c7abad6b', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'f12176189e4bec2969ff3f828658388a580701f430f2f22380097b9dd8e7df42', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '78ef794efabe34d4dbfae1d0337117e52b1e60597278502bc9d6d487f2219448', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': 'a4767ecff2f22efee3e584130c7bdf5d69d3a0e7116b488a1e3ddf1ee931c61a', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '539d59ced90495280cab1a4a3f5a4e76290fb858207a4a9027ed64d7e098e07b', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '66ef2444c72ed9f55407397756f2506836e90666a3870941d4b9c372a09da81a', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '6e3771e8cbcb96d3f84393063476a2374f2e9fa2ccd16ebf9742f1b0c1f1a1d6', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '8e06248c0edb814f5212bb23f7b607e0e5c1b95bfc0ab3de07e39f3b01cef732', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '522d1a219bed89845bea8c4e437b50356bbfb79722fd1002604bb096ca643b07', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '3c81d0782cb228d222b6812f83000fcb824d2da5d67f03b54d2ddb1f951b30f0', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '956f7f1dfa6e037025aa10d1dde553df9d316421767d182c5cd75738754661c1', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': 'f859b4b1383878851d7637477b5bf60c1b35284cea1c9c45b58ef6f0b0e2ca47'}
NEW_TABLES=('asal_baris_retur74','item_retur_aset74','retur_aset_efektif74')
NEW_FUNCTIONS=('_anggaran_pajak_dp74', '_aset_diretur74', '_baca_sumber_penyelesaian69', '_bukti_jurnal_aset74', '_bukti_retur_aset74', '_header_penyelesaian74', '_id_baris_retur74', '_komponen_pajak74', '_kunci_penyelesaian69', '_nilai_buku_retur_aset74', '_perintah_penyelesaian69', '_pin_sumber_lot72', '_replay_pelunasan74', '_request_retur_aset74', '_ringkasan_penyelesaian_inti69_70', '_simpan_pembayaran27', '_snapshot_balik_pembelian26', '_snapshot_penyelesaian_inti69_70', '_stop_retur_aset74', '_sumber_penyelesaian69', '_sumber_retur_aset74', '_sumber_retur_stok74', '_valuasi_retur_aset74', 'baca_penyelesaian_pembelian69', 'balik_pembayaran_item_biaya', 'balik_susut_fixture', 'bayar_item_biaya', 'jaga_bukti_penyelesaian69', 'jalankan_susut_aset62', 'koreksi_penerimaan_jasa', 'posting_susut_fixture', 'pratinjau_penyelesaian_pembelian69', 'registri_inti_keuangan74', 'simpan_nonstok_kandidat', 'simpan_penerimaan47', 'simpan_penyelesaian_pembelian69', 'simpan_rencana_susut_kandidat', 'terima_faktur_jasa')
SALES_TABLES=('peristiwa_penjualan47', 'gerakan_penjualan47', 'retur_penjualan47', 'item_retur_penjualan47', 'sumber_penyerahan47', 'versi_pengiriman46')
SALES_FUNCTIONS=('_penyerahan_retur47', '_penyerahan_retur_fisik74', '_retur_efektif50', '_snapshot_koreksi_retur50', '_snapshot_koreksi_retur_inti74', '_simpan_koreksi_retur_inti74', 'simpan_koreksi_retur47', 'simpan_koreksi_retur_sumber74', 'pratinjau_koreksi_retur_sumber74', '_dasar_balik_retur50', '_jaga_urutan_retur50', '_catat_retur_fisik47', '_catat_balik_retur_fisik47', '_vektor_retur_fisik47', 'simpan_retur47', '_simpan_retur_inti74', 'simpan_retur_sumber74', '_snapshot_retur50', '_snapshot_retur_inti74', '_dasar_retur_pengiriman74', '_source_ref_retur_pengiriman74', '_tulis_detail_retur50', '_validasi_detail_retur52', '_validasi_peristiwa_penjualan52', 'jaga_sumber_retur_pengiriman74', '_retur_pengiriman_belum_tagih74', '_kuota_pengiriman_belum_tagih74', '_validasi_kapasitas_peristiwa55', '_validasi_kapasitas_pesanan55', '_frontier_pesanan54', '_snapshot_tagihan48', 'rincian_sumber_tagihan53', '_belum_tagih_pesanan54', 'permintaan_penjualan56', 'pratinjau_retur_sumber74', '_referensi_retur74', '_isian_retur50', '_intent_retur_api74', '_status_retur_api74', '_simpan_retur_api74', '_sumber_retur_api74', '_daftar_sumber_retur_api74', '_ringkas_retur_api74', '_detail_retur_api74', '_daftar_retur_api74', '_riwayat_retur_api74', '_baca_retur_api74', '_pratinjau_retur_api74')
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES+SALES_TABLES))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS+SALES_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Exact73 table catalogue required')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Exact73 function catalogue required')
REGISTRY='SELECT lajur.registri_inti_keuangan74()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL"
COMPAT_REGISTRY=prior.REGISTRY
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
# Partial Sales DDL must fail closed even before registry/purchase pieces exist.
FOOTPRINT="SELECT to_regclass('lajur.item_retur_aset74')IS NOT NULL OR to_regclass('lajur.retur_aset_efektif74')IS NOT NULL OR to_regclass('lajur.asal_baris_retur74')IS NOT NULL OR to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL OR to_regprocedure('lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)')IS NOT NULL OR EXISTS(SELECT FROM pg_catalog.pg_namespace n JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid WHERE n.nspname='lajur'AND c.relname IN('retur_penjualan47','item_retur_penjualan47')AND a.attname IN('pengiriman46_versi_id','kurang_belum_tagih_minor','akun_belum_tagih')AND NOT a.attisdropped) OR EXISTS(SELECT FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN('_referensi_retur74','_intent_retur_api74','_penyerahan_retur_fisik74','jaga_sumber_retur_pengiriman74'))"
STARTUP_FOOTPRINT=FOOTPRINT

def digest(value):return type(value)is str and re.fullmatch('[0-9a-f]{64}',value)is not None

def pinned():
    if not(prior.pinned()and all(digest(x)for x in(MIGRATION_SHA,EXPECTED,CORE_AFTER,SYSTEM_AFTER))
           and PRIOR_MIGRATION_SHA==prior.MIGRATION_SHA and set(PRIOR_BEFORE)==set(PRIOR_AFTER)):
        return False
    checks=list(prior.catalogue_checks())
    observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
    return(len(observed)==len(checks)and PRIOR_REGISTRY_SHA not in PRIOR_BEFORE
           and all(digest(k)and digest(v)and observed.get(k)==v and digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items()))

def catalogue_checks():
    for query,params,expected in prior.catalogue_checks():
        key=hashlib.sha256(query.encode()).hexdigest()
        if key==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
        else:yield query,params,PRIOR_AFTER.get(key,expected)
    yield COMPAT_REGISTRY,None,PRIOR_MIGRATION_SHA
    yield CATALOG,None,EXPECTED

def _presence(row):
    if type(row)is not tuple or len(row)!=1 or type(row[0])is not bool:
        raise ValueError('Metadata inti keuangan belum dapat diverifikasi.')
    return row[0]

def _matches(row,expected):return type(row)is tuple and len(row)==1 and type(row[0])is type(expected)and row[0]==expected

def present(connection):return _presence(connection.execute(FOOTPRINT).fetchone())

def ready(connection):
    from . import pajak_pasangan_startup as extension
    if extension.present(connection):return extension.ready(connection)
    if not pinned()or not present(connection):return False
    if not _presence(connection.execute(AVAILABLE).fetchone()):return False
    return all(_matches(connection.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())

def installed(connection):
    if not present(connection):return False
    if not ready(connection):raise ValueError('Inti keuangan belum terverifikasi lengkap.')
    return True

async def async_ready(connection):
    from . import pajak_pasangan_startup as extension
    if await extension.async_present(connection):return await extension.async_ready(connection)
    if not pinned():return False
    if not _presence(await(await connection.execute(FOOTPRINT)).fetchone()):return False
    if not _presence(await(await connection.execute(AVAILABLE)).fetchone()):return False
    for q,p,e in catalogue_checks():
        if not _matches(await(await connection.execute(q,p)).fetchone(),e):return False
    return True

def expected_system_catalogue(connection):
    if not present(connection):return None
    from . import pajak_pasangan_startup as extension
    if extension.present(connection):return extension.expected_system_catalogue(connection)
    if not ready(connection):raise ValueError('Metadata inti keuangan belum terverifikasi lengkap.')
    return SYSTEM_AFTER
