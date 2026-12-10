"""Candidate successor74 contract. No activation or schema installation here."""
import hashlib,re
from . import payment_correction_startup73 as prior
VERSION='0074_inti_keuangan_retur_ppn'
PRIOR_MIGRATION_SHA=prior.MIGRATION_SHA
MIGRATION_SHA='6ed39b0bd75b57465d968e931a14598e3aa3bc8c8ddef7a3de5bffaeb8726e98'
EXPECTED='230d062afb488872d210b63a8be52371643d6fa301eecc3fb825338ad82bc3ea'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
SYSTEM_AFTER=prior.SYSTEM_AFTER
PRIOR_BEFORE={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '5942b0c39910529384ddcf2fa9a74a04ad1537716163628f057ba614a4f8655b', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '9b2748e7404acd6bb6fb64a6532c106aafcf9d375c31ffa0696ab47e554cbec7', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '1c2ae27fb82f370372da1d7c71f052774e2fb777990a00913805e1c4187590a0', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '6b6925a016ca64dce49031e8ba4c6164dd5c50b1fd2cbba6d2cbe3fa6e3d6bb9', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ca459826162f286738bce81b14db84bd4d82774bba7a33708bcfd35e3a2e1e1a', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '1f7bfa77158c907eee9b728f24039c19272990e9281cafcc2a0c05f575365f65', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '058cb05bbce5bf801f77d60a1c6f89dceda11ea69fc1222754cbb9b8ff67f62c', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '3e086147089293771c0aabe585ec9e6639ffa92000e93db73e2706c2abebfe6b', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'd6266c4270d9b29a1651ff4619865280cf97417959341e051a3191219d03f0e6', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '65aeedbcc1120d210fe9ce08fbc49ceb998c867042d60553b7b3ffebe9534b51', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '74177e541f3378fa505d28b276bb770dd24481080e85b1f212b123865a5cefd9', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': 'cc93551fd402094f89ce33923800100c992b5aec885c0599b28c4fff4cc862da', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '321d4a9a232a9ea1ed832f33d48d001f87c4d567331a7b906fa109ba5d01560a', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': '38b73905498a34dbac720c1c21a29125bc273ab08efe0f5ba1b0566ac20297a4'}
PRIOR_AFTER={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'f2bdead9246a7d329ee6ab5dd96ffdb7171d2db4898b901d63786cce2972d240', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '5c6ef4a76771fd256b89afffb6d74683899d0210b7e4bdc7f7346be46dab09ec', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'daad6ef896c219e3ac2eade09f30d08d11f1e2df78b58bc0e3154fc9821013e0', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'abba77860d0f791e028bcac09eabec255d0c82b640a30dace8db4ba722446085', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '257525a8c1a9456fcb1907375062d435c3a7d8f17e6e01f70d08dff14fd5203b', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '2a49c97e90426913afebca48f64e993a867a28368a66f8de43849ff66cb02a8b', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '47287ce7a4b3ab5a841f22110b0b848f5af0028eb66bb41f00c5376ac5828f83', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': 'f5a39978651a4962100382bc29810dbf640f17a286f7f35622c5bba12eb62cea', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '51706d4505ee103791f10b69158a5ef88c081cfbea7dc48d9ea275d06ce25c54', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': 'dedfecdcae8796897a773d55075e1de2bb31ed1d7b81bee22041f872500f6d8c', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '874f26d9e941b7e283d74a12a8de815a138c7561897ddf53dfb80c3d204dcee7', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '1d85f4fc7773a0bc989703ce4cb571f4f8c12c66945df1c4ed321656f5d68bfc', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': 'e61baea16abff8196b54c415865014f7e077575da523a6c0c625970f22d46313', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': 'd21624167a15fd5735be55931f8f31ab7947841df4305432a12351b587c6f824'}
NEW_TABLES=('asal_baris_retur74','item_retur_aset74','retur_aset_efektif74')
NEW_FUNCTIONS=('_anggaran_pajak_dp74', '_aset_diretur74', '_baca_sumber_penyelesaian69', '_bukti_jurnal_aset74', '_bukti_retur_aset74', '_header_penyelesaian74', '_id_baris_retur74', '_komponen_pajak74', '_kunci_penyelesaian69', '_nilai_buku_retur_aset74', '_perintah_penyelesaian69', '_pin_sumber_lot72', '_replay_pelunasan74', '_request_retur_aset74', '_ringkasan_penyelesaian_inti69_70', '_simpan_pembayaran27', '_snapshot_balik_pembelian26', '_snapshot_penyelesaian_inti69_70', '_stop_retur_aset74', '_sumber_penyelesaian69', '_sumber_retur_aset74', '_sumber_retur_stok74', '_valuasi_retur_aset74', 'baca_penyelesaian_pembelian69', 'balik_pembayaran_item_biaya', 'balik_susut_fixture', 'bayar_item_biaya', 'jaga_bukti_penyelesaian69', 'jalankan_susut_aset62', 'koreksi_penerimaan_jasa', 'posting_susut_fixture', 'pratinjau_penyelesaian_pembelian69', 'registri_inti_keuangan74', 'simpan_nonstok_kandidat', 'simpan_penerimaan47', 'simpan_penyelesaian_pembelian69', 'simpan_rencana_susut_kandidat', 'terima_faktur_jasa')
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Exact73 table catalogue required')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Exact73 function catalogue required')
REGISTRY='SELECT lajur.registri_inti_keuangan74()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL"
COMPAT_REGISTRY=prior.REGISTRY
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT to_regclass('lajur.item_retur_aset74')IS NOT NULL OR to_regclass('lajur.retur_aset_efektif74')IS NOT NULL OR to_regclass('lajur.asal_baris_retur74')IS NOT NULL OR to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL OR to_regprocedure('lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)')IS NOT NULL"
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
    if not pinned()or not present(connection):return False
    if not _presence(connection.execute(AVAILABLE).fetchone()):return False
    return all(_matches(connection.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())

def installed(connection):
    if not present(connection):return False
    if not ready(connection):raise ValueError('Inti keuangan belum terverifikasi lengkap.')
    return True

async def async_ready(connection):
    if not pinned():return False
    if not _presence(await(await connection.execute(FOOTPRINT)).fetchone()):return False
    if not _presence(await(await connection.execute(AVAILABLE)).fetchone()):return False
    for q,p,e in catalogue_checks():
        if not _matches(await(await connection.execute(q,p)).fetchone(),e):return False
    return True

def expected_system_catalogue(connection):
    if not present(connection):return None
    if not ready(connection):raise ValueError('Metadata inti keuangan belum terverifikasi lengkap.')
    return SYSTEM_AFTER
