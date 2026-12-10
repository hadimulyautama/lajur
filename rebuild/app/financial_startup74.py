"""Candidate successor74 contract. No activation or schema installation here."""
import hashlib,re
from . import payment_correction_startup73 as prior
VERSION='0074_inti_keuangan_retur_ppn'
PRIOR_MIGRATION_SHA=prior.MIGRATION_SHA
MIGRATION_SHA='40d029ac59853a36a3f9063beb27c6ce7e6e69f6984ab14481f51f60f74581dc'
EXPECTED='9ec3b1e7f90136f3c3132b5cb2bcb069201bd8e648ede379223000d518ef6c06'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
SYSTEM_AFTER=prior.SYSTEM_AFTER
PRIOR_BEFORE={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '5942b0c39910529384ddcf2fa9a74a04ad1537716163628f057ba614a4f8655b', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '9b2748e7404acd6bb6fb64a6532c106aafcf9d375c31ffa0696ab47e554cbec7', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '1f7bfa77158c907eee9b728f24039c19272990e9281cafcc2a0c05f575365f65', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '058cb05bbce5bf801f77d60a1c6f89dceda11ea69fc1222754cbb9b8ff67f62c', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '3e086147089293771c0aabe585ec9e6639ffa92000e93db73e2706c2abebfe6b', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'd6266c4270d9b29a1651ff4619865280cf97417959341e051a3191219d03f0e6', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '65aeedbcc1120d210fe9ce08fbc49ceb998c867042d60553b7b3ffebe9534b51', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '74177e541f3378fa505d28b276bb770dd24481080e85b1f212b123865a5cefd9', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': 'cc93551fd402094f89ce33923800100c992b5aec885c0599b28c4fff4cc862da', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '321d4a9a232a9ea1ed832f33d48d001f87c4d567331a7b906fa109ba5d01560a', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': '38b73905498a34dbac720c1c21a29125bc273ab08efe0f5ba1b0566ac20297a4'}
PRIOR_AFTER={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '1ce4440f20d1f6743488f57d4671337979226e9c91e9b6847066289f2760cf8f', 'eb4c23b0c94e319f5988a6056f4c4e14ca7b8f22cbdc25dfa2c2217cb81c8029': '5c6ef4a76771fd256b89afffb6d74683899d0210b7e4bdc7f7346be46dab09ec', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': 'c1265e1f7687f260118c4625e8d4bfb987bf9bb27233ef4121e99e62c3b522cc', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'd69e0f0fbd8034a36f333fa74693e490a42d148a7aa1d9ccb6ecd6dd9ee47ec0', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '8ebec925a1caba024431265f668c77d1082af149f633d3435b8a978f52316cec', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'fcf9c1176f05ac54df9545c7bad935e86682784e87ee425f03f2d876be33b773', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '67e245624e42961cde74adfcc3f37233185540998d02ed9e6ae28c816444a020', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '1b748669d27a86d2babbc4ff1cac04addc904451cf1f7fc3f5dbf9ad9616207d', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': 'eaec589cb6b6afe1f0216ec85929f217435580c191e3888fd322d5f7b20f29a1', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': 'fbefd3f1ce57fb054c77077554da94abf29588a2c834307108850d029a23df11', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': 'bd78b2732c8bec21ebda1266feee485ffe81edd56ae961b30cb62a4c50fe7666'}
NEW_TABLES=('asal_baris_retur74',)
NEW_FUNCTIONS=('_replay_pelunasan74','_komponen_pajak74','_anggaran_pajak_dp74','_id_baris_retur74','_header_penyelesaian74','_sumber_retur_stok74','registri_inti_keuangan74','bayar_item_biaya','balik_pembayaran_item_biaya','_simpan_pembayaran27','terima_faktur_jasa','koreksi_penerimaan_jasa','simpan_penerimaan47','_snapshot_balik_pembelian26')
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
FOOTPRINT="SELECT to_regclass('lajur.asal_baris_retur74')IS NOT NULL OR to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL OR to_regprocedure('lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)')IS NOT NULL"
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
