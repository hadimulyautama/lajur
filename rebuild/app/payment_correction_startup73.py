"""Exact successor73 readiness; pins calibrated by native compile and rollback."""
import hashlib,re
from . import lot_startup72 as prior
VERSION='0073_koreksi_pembayaran_tunggal'
PRIOR_MIGRATION_SHA='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
MIGRATION_SHA='b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf'
EXPECTED='38b73905498a34dbac720c1c21a29125bc273ab08efe0f5ba1b0566ac20297a4'
SYSTEM_AFTER='1c04cca64b7d23489f222731cf4ac2ff02f3ad4b3ec37d71c9bd789d9d07b436'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'a9a41579ff1eddf0279199331b768b62423c25b9dbce42fee136c7828fb66002', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '201aef6d2920657fa2b715c9f6485f56624ab8b8a21307547cca1427eefcaeca', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '97c06af4419abf47425a6a51ecc612b5ad62142d2a381e946079ded79e6e8cda', '98ae717bdf586fab3d65faa6dfa45a920654980543f85498660bddc7e02da190': '014587b9fb9062f281422290e43e1920dae48f4289dc9f1a79bbd4b2b521bd58', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '2d096a2e0cc3b1d230605aedc10f25789ebcb8fca12c1c9d25c24ac02b2c046f', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'fda708b4db5e90ad769cbd46f5f26e525d4250b94723adeaa93e87ceffb4a7fc', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '53e0640b060273484983f8e2423309f936c3df8ca513189bb7910fc8a52ae908', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '944d29101ac29f731e6e59cd7977d8bad4444f002ff320f49e0f93dc28d222f9', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '3f367660e67a0b5d838a41e065cd1248eb3536128113897272c2bbc73eef88a1', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '07206016f4b6798ce9ce8aca7af797b24057a84820209c6e9e7fb8c4f80b217e', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'f097afb7286de8c2a41804e6a9074769a78750463d730e37090e226b9ba5c76c', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': 'f31855310eeba976c851cf23b7d2a718a5131b704a612a091513efe5a40d674a', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '35e0349c5eb9f933f57d2a594a2dd99984fb71cb6b24f8035dff5a11281af3ea', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '08d5c4b07701662ec1a44dc6ac1a440459ef52649bb80841275894f786e473e3', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '6449548b27346d5570ba8b51fca549b2b23ff869fa0cf9f71b1ab7ea9900069f'}
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'dd60f3254fcbcca2f44ca1181389c5944bf7a7c0795dbc3ff2f1078df4404977', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '5942b0c39910529384ddcf2fa9a74a04ad1537716163628f057ba614a4f8655b', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '1c04cca64b7d23489f222731cf4ac2ff02f3ad4b3ec37d71c9bd789d9d07b436', '98ae717bdf586fab3d65faa6dfa45a920654980543f85498660bddc7e02da190': '1adac2856c13e57f4988e40ea0fb4e15edb3b34436654fd866b8bf2ab8913c38', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '1c2ae27fb82f370372da1d7c71f052774e2fb777990a00913805e1c4187590a0', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '6b6925a016ca64dce49031e8ba4c6164dd5c50b1fd2cbba6d2cbe3fa6e3d6bb9', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ca459826162f286738bce81b14db84bd4d82774bba7a33708bcfd35e3a2e1e1a', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '1f7bfa77158c907eee9b728f24039c19272990e9281cafcc2a0c05f575365f65', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '058cb05bbce5bf801f77d60a1c6f89dceda11ea69fc1222754cbb9b8ff67f62c', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '3e086147089293771c0aabe585ec9e6639ffa92000e93db73e2706c2abebfe6b', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'd6266c4270d9b29a1651ff4619865280cf97417959341e051a3191219d03f0e6', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '65aeedbcc1120d210fe9ce08fbc49ceb998c867042d60553b7b3ffebe9534b51', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '74177e541f3378fa505d28b276bb770dd24481080e85b1f212b123865a5cefd9', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': 'cc93551fd402094f89ce33923800100c992b5aec885c0599b28c4fff4cc862da', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '321d4a9a232a9ea1ed832f33d48d001f87c4d567331a7b906fa109ba5d01560a'}
NEW_TABLES=('koreksi_pembayaran73',)
NEW_FUNCTIONS=('_akar_pembayaran73', '_baca_koreksi73', '_baca_uang_inti72_73', '_bank_aktif_pembayaran73', '_batalkan_koreksi73', '_batalkan_uang_inti72_73', '_detail_pembayaran73', '_input_pembayaran73', '_invoice_bukti_koreksi73', '_jaga_koreksi73', '_perintah_koreksi73', '_pratinjau_uang_inti72_73', '_prelocked_koreksi73', '_rencana_koreksi73', '_riwayat_koreksi73', '_saldo_bukti_koreksi73', '_simpan_koreksi73', '_simpan_uang_inti72_73', '_status_koreksi73', '_sumber_nomor_jurnal37', '_sumber_nomor_jurnal_inti72_73', '_validasi_kaki_koreksi73', 'baca_uang_pemasok71', 'batalkan_permintaan_uang_pemasok71', 'pratinjau_koreksi_pembayaran73', 'pratinjau_uang_pemasok71', 'registri_koreksi_pembayaran73', 'simpan_koreksi_pembayaran73', 'simpan_uang_pemasok71')
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Exact72 table catalogue required')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Exact72 function catalogue required')
REGISTRY='SELECT lajur.registri_koreksi_pembayaran73()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_koreksi_pembayaran73()')IS NOT NULL"
COMPAT_REGISTRY=prior.REGISTRY
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname='koreksi_pembayaran73')OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='registri_koreksi_pembayaran73')"
STARTUP_FOOTPRINT=FOOTPRINT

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
        raise ValueError('Metadata koreksi pembayaran belum dapat diverifikasi.')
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
    # The old public registry must still return its exact72 compatibility hash.
    yield COMPAT_REGISTRY, None, PRIOR_MIGRATION_SHA
    yield CATALOG, None, EXPECTED


def ready(connection):
    if not pinned():return False
    from . import financial_startup74 as successor
    if successor.present(connection):return successor.ready(connection)
    if not present(connection):
        return False
    if not _presence(connection.execute(AVAILABLE).fetchone()):
        return False
    return all(_matches(connection.execute(q, p).fetchone(), e)
               for q, p, e in catalogue_checks())


def installed(connection):
    if not present(connection):
        return False
    if not ready(connection):
        raise ValueError('Pembacaan koreksi pembayaran belum terverifikasi lengkap.')
    return True


async def async_ready(connection):
    if not pinned():
        return False
    from . import financial_startup74 as successor
    if successor._presence(await(await connection.execute(successor.FOOTPRINT)).fetchone()):
        return await successor.async_ready(connection)
    if not _presence(await (await connection.execute(FOOTPRINT)).fetchone()):
        return False
    if not _presence(await (await connection.execute(AVAILABLE)).fetchone()):
        return False
    for query, params, expected in catalogue_checks():
        if not _matches(await (await connection.execute(query, params)).fetchone(), expected):
            return False
    return True


def expected_system_catalogue(connection):
    from . import financial_startup74 as successor
    if successor.present(connection):return successor.expected_system_catalogue(connection)
    if not present(connection):
        return None
    if not ready(connection):
        raise ValueError('Metadata koreksi pembayaran belum terverifikasi lengkap.')
    return SYSTEM_AFTER
