"""Proses web baru; rute bisnis tetap tertutup sampai autentikasi siap."""
import os
import psycopg
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from . import db,transfer_gate,saldo_awal_gate, persediaan_gate, faktur_hapus_gate,faktur_koreksi_gate,penerimaan_koreksi_gate, pemulihan_web, dokumen_biaya_koreksi_gate, dokumen_biaya_hapus_gate
from fastapi.responses import PlainTextResponse, RedirectResponse
from . import biaya_terutang, dokumen_biaya_gate, faktur_jasa_web, kontak, koreksi_item_gate, pajak, produk
from .biaya_terutang_web import router as biaya_terutang_router
from .pajak_web import router as pajak_router
from .kontak_web import router as kontak_router
from .produk_web import router as produk_router
from .manufaktur_web import router as manufaktur_router
from . import manufaktur_gate
from .konfigurasi import database
from .web import router
from .kas_bank_web import router as kas_bank_router

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
from .list_paging import ListPreferences
app.add_middleware(ListPreferences)
from .header_navigasi import HeaderRequestContext
app.add_middleware(HeaderRequestContext)
from .frontend_assets import router as frontend_assets_router
app.include_router(frontend_assets_router)
from .pwa import router as pwa_router
app.include_router(pwa_router)
app.add_exception_handler(StarletteHTTPException, pemulihan_web.http_error)
app.add_exception_handler(RequestValidationError, pemulihan_web.validation_error)
app.include_router(router)
from .akun_console.presentation.endpoints import router as akun_console_router
app.include_router(akun_console_router)
app.include_router(kas_bank_router)
from .rekonsiliasi_bank_web import router as rekonsiliasi_bank_router
app.include_router(rekonsiliasi_bank_router)
from .buku_besar_web import router as buku_besar_router
app.include_router(buku_besar_router)
from .jurnal_berulang_web import router as jurnal_berulang_router
app.include_router(jurnal_berulang_router)
from .biaya_dimuka_web import router as biaya_dimuka_router
from .biaya_dimuka_penanggung_web import router as biaya_dimuka_penanggung_router
# Specific administrative paths precede the parent generic {root}/{kind} POST.
app.include_router(biaya_dimuka_penanggung_router)
app.include_router(biaya_dimuka_router)
from .jurnal_umum_web import router as jurnal_umum_router
from . import jurnal_umum_gate
app.include_router(jurnal_umum_router)
from .laba_rugi_web import router as laba_rugi_router
app.include_router(laba_rugi_router)
from .neraca_saldo_web import router as neraca_saldo_router
app.include_router(neraca_saldo_router)
from .report_catalog_web import router as report_catalog_router
app.include_router(report_catalog_router)
app.include_router(kontak_router)
app.include_router(produk_router)
# Upgrade only the conversion workspace; old document/form URLs remain valid.
if os.getenv('LAJUR_PHYSICAL_LOTS72_ENABLED')=='1':
    from .lot_conversion_web import router as lot_conversion_web_router
    app.include_router(lot_conversion_web_router)
from .konversi_koreksi_web import router as konversi_koreksi_router
app.include_router(konversi_koreksi_router)
from .konversi_web import router as konversi_router
app.include_router(konversi_router)
app.include_router(manufaktur_router)
from .persediaan_web import router as persediaan_router
app.include_router(persediaan_router)
from .saldo_awal_web import router as saldo_awal_router
app.include_router(saldo_awal_router)
from .transfer_web import router as transfer_router
app.include_router(transfer_router)
from .transfer_koreksi_web import router as transfer_koreksi_router
app.include_router(transfer_koreksi_router)
from .receiving_web import router as receiving_web_router
from .receiving_api import router as receiving_api_router
app.include_router(receiving_web_router)
app.include_router(receiving_api_router)
from .purchasing_web import router as purchasing_web_router
from .purchasing_api import router as purchasing_api_router
app.include_router(purchasing_web_router)
app.include_router(purchasing_api_router)
from .advances_api import router as advances_api_router
app.include_router(advances_api_router)
from .supplier_money_api import router as supplier_money_api_router
app.include_router(supplier_money_api_router)
from .lot_conversion_api import router as lot_conversion_api_router
app.include_router(lot_conversion_api_router)
from .sales_returns_api import router as sales_returns_api_router
from .sales_returns_web import router as sales_returns_web_router
app.include_router(sales_returns_api_router)
app.include_router(sales_returns_web_router)
from .pengadaan67_web import router as pengadaan67_router
app.include_router(pengadaan67_router)
from .pembelian_web import router as pembelian_router
app.include_router(pembelian_router)
from .pembelian_bayar_web import router as pembelian_bayar_router
app.include_router(pembelian_bayar_router)
app.include_router(pajak_router)
app.include_router(biaya_terutang_router)
from .penawaran_web import router as penawaran_router
app.include_router(penawaran_router)
from .pengiriman_web import router as pengiriman_router
app.include_router(pengiriman_router)
from .tagihan47_aksi_web import router as tagihan47_aksi_router
app.include_router(tagihan47_aksi_router)
from .dp_pemesanan_web import router as dp_pemesanan_router
app.include_router(dp_pemesanan_router)
from .pemesanan_web import router as pemesanan_router
app.include_router(pemesanan_router)
from .tagihan47_web import router as tagihan47_router
app.include_router(tagihan47_router)
from .penjualan_barang_web import router as penjualan_barang_router
app.include_router(penjualan_barang_router)
if dokumen_biaya_gate.enabled():
    from .dokumen_biaya_draf_web import router as dokumen_router
    app.include_router(dokumen_router)
    from .dokumen_biaya_koreksi_web import router as koreksi_dokumen_router
    app.include_router(koreksi_dokumen_router)
    from .dokumen_biaya_hapus_web import router as hapus_biaya_router
    app.include_router(hapus_biaya_router)
if faktur_jasa_web.enabled():
    from .faktur_hapus_web import router as faktur_hapus_router
    app.include_router(faktur_hapus_router)
    app.include_router(faktur_jasa_web.router)
    from .penerimaan_koreksi_web import router as penerimaan_koreksi_router
    app.include_router(penerimaan_koreksi_router)
    from .faktur_koreksi_web import router as faktur_koreksi_router
    app.include_router(faktur_koreksi_router)


from .biaya_berulang58_web import router as biaya_berulang58_router
app.include_router(biaya_berulang58_router)

# Release gates inside every asset route reject disabled/partial installations.
# The old standalone evidence simulator is deliberately not mounted.
from .pembelian_aset65_web import router as pembelian_aset65_router
app.include_router(pembelian_aset65_router)
from .aset_register_web import router as aset_register_router
from .aset_pengaturan62_web import router as aset_pengaturan_router
from .aset_nonstok_web import router as aset_nonstok_router
from .aset_penawaran_web import router as aset_penawaran_router
from .aset_penerimaan_web import router as aset_penerimaan_router
from .aset_susut_web import router as aset_susut_router
from .aset_susut_posting_web import router as aset_susut_posting_router
from .aset_susut_koreksi_web import router as aset_susut_koreksi_router
for asset_router in (aset_pengaturan_router,aset_penawaran_router,aset_penerimaan_router,aset_susut_koreksi_router,
                     aset_susut_posting_router,aset_susut_router,aset_nonstok_router,aset_register_router):
    app.include_router(asset_router)

@app.on_event('startup')
async def start_asset_depreciation():
    import asyncio
    from . import aset_susut62_runner as runner
    app.state.asset_depreciation_stop=None
    app.state.asset_depreciation_task=None
    if runner.enabled():
        app.state.asset_depreciation_stop=asyncio.Event()
        app.state.asset_depreciation_task=asyncio.create_task(runner.serve(app.state.asset_depreciation_stop))

@app.on_event('startup')
async def start_recurring_expenses():
    import asyncio
    from . import biaya_berulang58_runner as runner
    app.state.expense_recurring_stop=None
    app.state.expense_recurring_task=None
    if runner.enabled():
        app.state.expense_recurring_stop=asyncio.Event()
        app.state.expense_recurring_task=asyncio.create_task(runner.serve(app.state.expense_recurring_stop))

@app.on_event('startup')
async def start_recurring():
    import asyncio
    from . import jurnal_berulang_runner as recurring
    app.state.recurring_stop=None
    app.state.recurring_task=None
    if recurring.enabled():
        app.state.recurring_stop=asyncio.Event()
        app.state.recurring_task=asyncio.create_task(recurring.serve(app.state.recurring_stop))

@app.on_event('startup')
async def start_prepaid():
    import asyncio
    from . import biaya_dimuka_runner as prepaid
    app.state.prepaid_stop=None
    app.state.prepaid_task=None
    if prepaid.enabled():
        app.state.prepaid_stop=asyncio.Event()
        app.state.prepaid_task=asyncio.create_task(prepaid.serve(app.state.prepaid_stop))

@app.on_event('shutdown')
async def stop_schedules():
    import asyncio
    tasks=[]
    # Stop both schedulers before waiting; the shutdown budget is shared.
    for name in ('recurring','prepaid','expense_recurring','asset_depreciation'):
        stop=getattr(app.state,name+'_stop',None)
        task=getattr(app.state,name+'_task',None)
        if stop is not None:stop.set()
        if task is not None:tasks.append(task)
    if tasks:
        try:await asyncio.wait_for(asyncio.gather(*tasks,return_exceptions=True),22)
        except TimeoutError:
            for task in tasks:task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)


@app.middleware('http')
async def host_guard(request, call_next):
    # Railway health probes may use an infrastructure Host; no business route
    # receives that exception.
    if (os.environ.get('LAJUR_POSTING_ENABLED', '') != '1' and
        (request.url.path == '/akun' or request.url.path.startswith('/akun/') or request.url.path == '/buku-besar' or request.url.path == '/kas-bank' or request.url.path.startswith('/kas-bank/') or request.url.path.startswith('/jurnal/')
         or (request.url.path.startswith('/draf/') and request.url.path.endswith('/posting')))):
        return PlainTextResponse('Tidak tersedia', status_code=404)
    if request.url.path != '/health':
        from .web import _settings
        try: host, _ = _settings()
        except Exception: return PlainTextResponse('Belum siap', status_code=503)
        if request.headers.get('host') != host:
            return PlainTextResponse('Tidak tersedia', status_code=400)
    return await call_next(request)


@app.get('/')
def index():
    return RedirectResponse('/login', status_code=303)


@app.get('/health')
def health():
    try:
        from .web import _settings
        _settings()
        config = database(dict(os.environ))
        with psycopg.connect(options=db.OPTIONS, host=config.host, dbname=config.nama, user=config.pengguna,
                             password=config.sandi, sslmode='verify-full', sslrootcert=config.ca,
                             connect_timeout=3) as connection:
            from . import aset_gate62
            from .health_catalogue import HealthCatalogue
            connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            from .metadata_catalogue import checks as metadata_checks
            # The selector itself validates metadata. Reuse those exact reads in
            # this same RR/read-only transaction, retaining the selected contract.
            connection=HealthCatalogue(connection,metadata_checks())
            connection=HealthCatalogue(connection,aset_gate62.contract(connection).catalogue_checks())
            from . import nomor_jurnal_gate as numbering
            if (numbering.configured() or numbering.installed(connection)) and not numbering.ready(connection):
                raise ValueError('Penomoran jurnal belum siap.')
            if (faktur_hapus_gate.enabled() or faktur_hapus_gate.installed(connection)) and (
                    not faktur_jasa_web.enabled() or not faktur_koreksi_gate.ready(connection) or not faktur_hapus_gate.ready(connection)):
                raise ValueError('Hapus faktur belum siap.')
            if (faktur_koreksi_gate.enabled() or faktur_koreksi_gate.installed(connection)) and (
                    not faktur_jasa_web.enabled() or not faktur_koreksi_gate.ready(connection)):
                raise ValueError('Koreksi faktur belum siap.')
            if (penerimaan_koreksi_gate.enabled() or penerimaan_koreksi_gate.installed(connection)) and (
                    not faktur_jasa_web.enabled() or not penerimaan_koreksi_gate.ready(connection)):
                raise ValueError('Koreksi penerimaan belum siap.')
            if (dokumen_biaya_hapus_gate.enabled() or dokumen_biaya_hapus_gate.installed(connection)) and (
                    not dokumen_biaya_gate.enabled() or not dokumen_biaya_hapus_gate.ready(connection)):
                raise ValueError('Hapus Biaya belum siap.')
            if (dokumen_biaya_koreksi_gate.enabled() or dokumen_biaya_koreksi_gate.installed(connection)) and (
                    not dokumen_biaya_gate.enabled() or not dokumen_biaya_koreksi_gate.ready(connection)):
                raise ValueError('Koreksi dokumen Biaya belum siap.')
            if faktur_jasa_web.ppn_configured() and (not faktur_jasa_web.ppn_enabled() or not faktur_jasa_web.ppn_ready(connection)):
                raise ValueError('PPN Faktur Jasa belum siap.')
            if faktur_jasa_web.configured() and (not faktur_jasa_web.enabled() or not faktur_jasa_web.ready(connection)):
                raise ValueError('Faktur Jasa belum siap.')
            if koreksi_item_gate.enabled() and (not dokumen_biaya_gate.enabled() or not koreksi_item_gate.ready(connection)):
                raise ValueError('Koreksi pembayaran item belum siap.')
            if dokumen_biaya_gate.configured() and (
                    not dokumen_biaya_gate.enabled() or not dokumen_biaya_gate.ready(connection)):
                raise ValueError('Modul dokumen Biaya belum siap.')
            if os.environ.get('LAJUR_BIAYA_TERUTANG_ENABLED') == '1':
                if not biaya_terutang.enabled() or not biaya_terutang.ready(connection):
                    raise ValueError('Modul Biaya Terutang belum siap.')
            if pajak.enabled() and not pajak.ready(connection):
                raise ValueError('Migrasi katalog PPN belum siap.')
            from . import rekonsiliasi_bank_gate as bank_matching
            from . import aset_gate62 as assets
            asset_present,asset_ready,asset_automatic_ready=assets.health_readiness(connection)
            # Bank.ready delegates to this exact successor when assets exist.
            # Reuse the same result within this request, never across requests.
            if (bank_matching.configured() or bank_matching.installed(connection)) and not (
                    asset_ready if asset_present else bank_matching.ready(connection)):
                raise ValueError('Reader Rekonsiliasi Bank belum siap.')
            if asset_present and not asset_ready:
                raise ValueError('Instalasi Aset Tetap belum terverifikasi.')
            if os.getenv('LAJUR_ASET_TETAP_ENABLED')=='1'and not assets.enabled():
                raise ValueError('Aset Tetap memerlukan posting aktif.')
            if assets.enabled()and not asset_automatic_ready:
                raise ValueError('Aset Tetap memerlukan kontrak otomasi lengkap.')
            if os.getenv('LAJUR_ASET_SUSUT_RUNNER_ENABLED')=='1'and(not assets.writable()or not asset_automatic_ready or not assets.worker_ready(connection)):
                raise ValueError('Worker aset memerlukan fitur dan reader otomasi aktif.')
            if asset_present and any(value=='1'for name,value in os.environ.items()if name.startswith('LAJUR_ASET_')and('CANDIDATE'in name or'ISOLATED'in name)):
                raise ValueError('Mode fixture terpisah tidak boleh aktif pada instalasi aset formal.')
            from . import pembelian_gate,pembelian_bayar_gate,pembelian_ppn60_gate
            if pembelian_ppn60_gate.configured() and not pembelian_gate.writable():
                raise ValueError('PPN Pembelian memerlukan Pembelian Barang dan posting persediaan aktif.')
            if pembelian_bayar_gate.configured() and(not pembelian_bayar_gate.writable() or not pembelian_bayar_gate.installed(connection) or not pembelian_bayar_gate.ready(connection)):
                raise ValueError('Pembayaran pembelian belum siap.')
            if (pembelian_gate.configured() or pembelian_gate.installed(connection)) and not pembelian_gate.ready(connection):
                raise ValueError('Reader pembelian barang belum siap.')
            if (transfer_gate.configured() or transfer_gate.installed(connection)) and not transfer_gate.ready(connection):
                raise ValueError('Reader transfer gudang belum siap.')
            if (saldo_awal_gate.configured() or saldo_awal_gate.installed(connection)) and not saldo_awal_gate.ready(connection):
                raise ValueError('Reader saldo awal/kartu stok belum siap.')
            if (persediaan_gate.configured() or persediaan_gate.installed(connection)) and (
                    not persediaan_gate.ready(connection) or (persediaan_gate.configured() and not persediaan_gate.enabled())):
                raise ValueError('Gudang dan profil persediaan belum siap.')
            from . import penjualan_barang_gate
            if (penjualan_barang_gate.configured() or penjualan_barang_gate.installed(connection)) and not penjualan_barang_gate.ready(connection):
                raise ValueError('Faktur Barang belum siap.')
            from . import konversi_gate
            if (konversi_gate.configured() or konversi_gate.installed(connection)) and not konversi_gate.ready(connection):
                raise ValueError('Konversi Produk belum siap.')
            from . import biaya_dimuka_gate as prepaid_gate
            from . import biaya_dimuka_penanggung_gate as prepaid_owner
            if prepaid_owner.configured() and not prepaid_gate.configured():
                raise ValueError('Pengalihan penanggung jawab memerlukan Biaya Dibayar di Muka aktif.')
            if(prepaid_owner.configured() or prepaid_owner.installed(connection))and not prepaid_owner.ready(connection):
                raise ValueError('Pengalihan penanggung jawab biaya dibayar di muka belum siap.')
            from . import biaya_dimuka_koreksi_gate as prepaid_correction
            if prepaid_correction.configured() and not prepaid_gate.configured():
                raise ValueError('Koreksi biaya di muka memerlukan modul pembayaran aktif.')
            if (prepaid_correction.configured() or prepaid_correction.installed(connection)) and not prepaid_correction.ready(connection):
                raise ValueError('Koreksi biaya dibayar di muka belum siap.')
            if prepaid_gate.runner_configured() and not prepaid_gate.configured():
                raise ValueError('Pengakuan bulanan memerlukan Biaya Dibayar di Muka aktif.')
            if prepaid_gate.configured() and os.environ.get('LAJUR_POSTING_ENABLED')!='1':
                raise ValueError('Biaya Dibayar di Muka memerlukan posting aktif.')
            if (prepaid_gate.configured() or prepaid_gate.installed(connection)) and not prepaid_gate.ready(connection):
                raise ValueError('Biaya Dibayar di Muka belum siap.')
            from . import jurnal_berulang_gate as recurring_gate
            if recurring_gate.configured() and not jurnal_umum_gate.configured():
                raise ValueError('Transaksi Berulang memerlukan Jurnal Umum aktif.')
            if recurring_gate.runner_configured() and not recurring_gate.configured():
                raise ValueError('Pelaksana jadwal memerlukan fitur aktif.')
            if recurring_gate.runner_configured() and os.environ.get('LAJUR_POSTING_ENABLED')!='1':
                raise ValueError('Pelaksanaan Transaksi Berulang memerlukan posting aktif.')
            if (recurring_gate.configured() or recurring_gate.installed(connection)) and not recurring_gate.ready(connection):
                raise ValueError('Transaksi Berulang belum siap.')
            if (jurnal_umum_gate.configured() or jurnal_umum_gate.installed(connection)) and not jurnal_umum_gate.ready(connection):
                return PlainTextResponse('not ready',status_code=503)
            from . import pengiriman_gate
            if (pengiriman_gate.enabled() or pengiriman_gate.installed(connection)) and not pengiriman_gate.ready(connection):
                raise ValueError('Pengiriman belum siap.')
            from . import pemesanan_gate
            if (pemesanan_gate.enabled() or pemesanan_gate.installed(connection)) and not pemesanan_gate.ready(connection):
                raise ValueError('Pemesanan belum siap.')
            from . import penawaran_gate
            if (penawaran_gate.enabled() or penawaran_gate.installed(connection)) and not penawaran_gate.ready(connection):
                raise ValueError('Penawaran belum siap.')
            if (manufaktur_gate.configured() or manufaktur_gate.installed(connection)) and not manufaktur_gate.ready(connection):
                raise ValueError('Master manufaktur belum siap.')
            if produk.enabled() and not produk.ready(connection):
                raise ValueError('Migrasi produk belum siap.')
            if kontak.enabled() and not kontak.ready(connection):
                raise ValueError('Migrasi kontak belum siap.')
            if not connection.pgconn.ssl_in_use:
                raise ValueError
            check = connection.execute("""SELECT
                to_regclass('lajur.sesi') IS NOT NULL,
                to_regclass('lajur.pengguna') IS NOT NULL,
                to_regclass('lajur.prinsipal') IS NOT NULL,
                to_regclass('lajur.draf') IS NOT NULL,
                EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=current_user
                        AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb),
                current_database(),current_user""").fetchone()
            if check != (True, True, True, True, True, config.nama, config.pengguna):
                raise ValueError
    except Exception:
        return PlainTextResponse('Belum siap', status_code=503, headers={'Cache-Control': 'no-store'})
    if os.environ.get('LAJUR_POSTING_ENABLED', '') == '1':
        try:
            with psycopg.connect(options=db.OPTIONS, host=config.host, dbname=config.nama, user=config.pengguna,
                                 password=config.sandi, sslmode='verify-full', sslrootcert=config.ca,
                                 connect_timeout=3) as connection:
                ready = connection.execute("""SELECT
                    pg_catalog.to_regclass('lajur.audit_rekening') IS NOT NULL,
                    pg_catalog.to_regprocedure('lajur.buat_rekening(text,text,text,text,text)') IS NOT NULL,
                    pg_catalog.to_regprocedure('lajur.ubah_rekening(text,text,text,text,text,boolean)') IS NOT NULL,
                    pg_catalog.to_regprocedure('lajur.siapkan_akun_awal()') IS NOT NULL,
                    pg_catalog.to_regclass('lajur.jurnal') IS NOT NULL,
                    pg_catalog.to_regclass('lajur.baris_jurnal') IS NOT NULL,
                    pg_catalog.to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)') IS NOT NULL""").fetchone()
                if ready != (True, True, True, True, True, True, True):
                    raise ValueError
                grants = connection.execute("""SELECT count(*),
                    COALESCE(bool_and(COALESCE(
                        NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolcreatedb AND NOT r.rolcreaterole
                        AND pg_catalog.has_function_privilege(r.oid, 'lajur.buat_rekening(text,text,text,text,text)', 'EXECUTE')
                        AND pg_catalog.has_function_privilege(r.oid, 'lajur.ubah_rekening(text,text,text,text,text,boolean)', 'EXECUTE')
                        AND pg_catalog.has_function_privilege(r.oid, 'lajur.siapkan_akun_awal()', 'EXECUTE')
                        AND NOT pg_catalog.has_table_privilege(r.oid, 'lajur.rekening', 'INSERT,UPDATE,DELETE,TRUNCATE')
                        AND NOT pg_catalog.has_table_privilege(r.oid, 'lajur.audit_rekening', 'SELECT,INSERT,UPDATE,DELETE')
                        AND pg_catalog.has_function_privilege(r.oid, 'lajur.posting_draf(uuid,integer,date,uuid)', 'EXECUTE')
                        AND pg_catalog.has_table_privilege(r.oid, 'lajur.jurnal', 'SELECT')
                        AND pg_catalog.has_table_privilege(r.oid, 'lajur.baris_jurnal', 'SELECT')
                        AND NOT pg_catalog.has_table_privilege(r.oid, 'lajur.jurnal', 'INSERT,UPDATE,DELETE,TRUNCATE')
                        AND NOT pg_catalog.has_table_privilege(r.oid, 'lajur.baris_jurnal', 'INSERT,UPDATE,DELETE,TRUNCATE')
                        AND NOT pg_catalog.has_table_privilege(r.oid, 'lajur.audit_posting', 'SELECT,INSERT,UPDATE,DELETE')
                        AND NOT pg_catalog.has_schema_privilege(r.oid, 'lajur', 'CREATE'), false)), false),
                    NOT pg_catalog.has_table_privilege(current_user, 'lajur.jurnal', 'SELECT,INSERT,UPDATE,DELETE')
                    FROM lajur.prinsipal p
                    JOIN lajur.keanggotaan k ON (k.pengguna_id,k.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
                    JOIN lajur.pengguna u ON u.id=k.pengguna_id
                    JOIN lajur.perusahaan c ON c.id=k.perusahaan_id
                    LEFT JOIN pg_catalog.pg_roles r ON r.oid=p.role_oid AND r.rolname=p.role_name
                    WHERE coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'""").fetchone()
                if not grants or grants[0] < 1 or grants[1:] != (True, True):
                    raise ValueError
        except Exception:
            return PlainTextResponse('Belum siap', status_code=503, headers={'Cache-Control': 'no-store'})
    return PlainTextResponse('ok', headers={'Cache-Control': 'no-store'})

# Private read-only preview; no /laporan host, sidebar or closing writer.
from .purchase_documents_web import router as purchase_documents_router
app.include_router(purchase_documents_router)
from .expenses_web import router as expenses_router
app.include_router(expenses_router)
from .asset_register_web import router as asset_register_api_router
app.include_router(asset_register_api_router)
from .cash_bank_web import router as cash_bank_router
app.include_router(cash_bank_router)
from .sales_documents_web import router as sales_documents_router
app.include_router(sales_documents_router)
from .closing_preview_web import router as closing_preview_router
app.include_router(closing_preview_router)
from .period_control_web import router as period_control_router
from .asset_adjustment_web import router as asset_adjustment_router
app.include_router(period_control_router)
app.include_router(asset_adjustment_router)
from .canonical_reports_web import router as canonical_reports_router
app.include_router(canonical_reports_router)

# Read-only settings document; existing host/session/company guards stay in force.
from .settings_web import router as settings_web_router
app.include_router(settings_web_router)

from .dashboard_web import router as dashboard_router
app.include_router(dashboard_router)
