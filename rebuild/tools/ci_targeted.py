"""Bounded unit checks selected by changed Lajur paths. Never starts integration/full CI."""
from fnmatch import fnmatch
from pathlib import Path
import argparse
import ast
import json
import os
import re
import subprocess
import sys

RULES=(
    (('rebuild/app/catalogue_batch95.py','rebuild/app/financial_startup74.py'),('test_catalogue_batch95.py','test_financial_startup74.py','test_readiness_dedup94.py','test_payment_correction_startup73.py','test_lot_startup72.py','test_health_catalogue.py')),
    (('rebuild/app/payment_correction*.py','rebuild/tools/payment_correction73*.py','backend/migrations/0073_*.sql','rebuild/tests/test_payment_correction*.py'),('test_payment_correction*.py','test_supplier_money*.py','test_lot_startup72*.py','test_aset_system_successor70.py','test_aset_reader72.py','test_pembelian_bayar.py','test_rekonsiliasi_wiring61.py')),
    (('rebuild/app/supplier_money*.py','rebuild/tools/purchasing71_source.py','backend/migrations/0071_*.sql'),('test_supplier_money*.py','test_advances_startup70.py','test_pembelian_bayar.py','test_purchasing_web.py','test_receiving_ingress.py')),
    (('rebuild/app/lot_*.py','rebuild/tools/physical72_source.py','rebuild/tools/package72*.py','backend/migrations/0072_*.sql'),('test_lot_*.py','test_lot72*.py','test_package72_tools.py','test_konversi*.py','test_dasar_biaya.py','test_manufaktur*.py','test_purchasing_web.py','test_receiving_ingress.py')),
    (('rebuild/app/advances*.py','rebuild/app/purchasing*.py','rebuild/tools/advances70*.py','rebuild/tools/purchasing70_source.py','backend/migrations/0070_*.sql','rebuild/qa/dp86/*'),('test_advances*.py','test_purchasing*.py','test_receiving_ingress.py','test_receiving_startup68.py','test_receiving_web.py','test_receiving_process.py')),
    (('rebuild/app/pengadaan*.py','rebuild/app/pembelian_navigasi67.py','rebuild/migrations/0067_*.sql','rebuild/tools/pengadaan67*.py','rebuild/qa/pengadaan67/*'),('test_pengadaan*.py','test_aset*.py','test_pembelian*.py','test_role_login_gate.py','test_header_navigasi.py','test_header_context70.py','test_daftar_transaksi_mobile70.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/migrations/0066_*.sql','rebuild/tools/aset66_*.py','rebuild/tools/ppn_aset66_source.py','rebuild/qa/ppn_aset66/*'),('test_aset*.py','test_pembelian*.py','test_role_login_gate.py','test_otomasi_perusahaan.py','test_berulang_perusahaan.py','test_shell_stream.py')),
    (('rebuild/app/aset_*.py','rebuild/migrations/0062_*.sql','rebuild/migrations/0063_*.sql','rebuild/migrations/0064_*.sql','rebuild/tools/aset6[234]*.py','rebuild/qa/aset_tetap/formal64/*','rebuild/tests/test_aset*.py'),('test_aset*.py','test_rekonsiliasi_gate61.py','test_rekonsiliasi_startup61.py','test_role_login_gate.py','test_otomasi_perusahaan.py','test_berulang_perusahaan.py','test_jurnal_berulang_runner.py','test_biaya_dimuka_runner.py','test_biaya_berulang58_runner.py','test_nomor_jurnal.py','test_sumber_nomor_jurnal.py','test_header_navigasi.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/app/rekonsiliasi_bank*.py','rebuild/app/kas_bank_web.py','rebuild/app/role_login_gate.py','rebuild/migrations/0061_*.sql','rebuild/tools/rekonsiliasi61*.py','rebuild/tests/test_rekonsiliasi*.py'),('test_rekonsiliasi*.py','test_kas_bank.py','test_role_login_gate.py','test_pembelian_ppn60*.py','test_penawaran_startup.py','test_otomasi_perusahaan.py','test_berulang_perusahaan.py','test_jurnal_berulang_runner.py','test_biaya_dimuka_runner.py','test_biaya_berulang58_runner.py','test_neraca_saldo*.py','test_cetak_biaya_data.py','test_dokumen_biaya_cetak_tampilan.py','test_header_navigasi.py','test_header_context70.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/app/dokumen_biaya_cetak*.py','rebuild/tests/test_cetak_biaya_data.py','rebuild/tests/test_dokumen_biaya_cetak_tampilan.py'),('test_cetak_biaya_data.py','test_dokumen_biaya_cetak_tampilan.py','test_biaya69_presentasi.py','test_riwayat_mobile70.py','test_shell_stream.py')),
    (('rebuild/app/neraca_saldo*.py','rebuild/tests/*neraca_saldo*.py'),('test_neraca_saldo*.py','test_isian_tanggal.py','test_shell_stream.py','test_list_paging.py')),
    (('rebuild/app/daftar_transaksi_mobile.py','rebuild/app/list_paging_client.py'),('test_daftar_transaksi_mobile70.py','test_daftar_lain70.py','test_master_cards70.py','test_grup_cards70_delta.py','test_master_audit70.py','test_laba_rugi_mobile70.py','test_header_context70.py','test_riwayat_mobile70.py','test_list_paging.py','test_header_navigasi.py','test_sidebar.py','test_shell_stream.py')),
    (
        ('rebuild/app/biaya69*.py','rebuild/app/biaya_berulang58*.py','rebuild/app/biaya_berulang59*.py','rebuild/app/biaya_lunas57*.py',
         'rebuild/app/dokumen_biaya_daftar.py','rebuild/app/biaya_request_family.py',
         'rebuild/migrations/0057_biaya_lunas.sql','rebuild/migrations/0058_biaya_berulang.sql','rebuild/migrations/0059_biaya_berulang_ppn.sql',
         'rebuild/tools/biaya69*.py','rebuild/tools/biaya70*.py','rebuild/tools/provision_eksekutor_perusahaan.py',
         'rebuild/tests/test_biaya69*.py','rebuild/tests/test_biaya_berulang58*.py','rebuild/tests/test_biaya_berulang59*.py','rebuild/tests/test_biaya70*.py','rebuild/tests/biaya_berulang59_generator.py',
         'rebuild/tests/test_biaya_lunas57.py','rebuild/tests/test_biaya_request_family.py','rebuild/tests/test_provision_eksekutor_fixture.py'),
        ('test_biaya70*.py','test_biaya69*.py','test_biaya_berulang59*.py','test_biaya_berulang58*.py','test_biaya_lunas57.py','test_biaya_request_family.py',
         'test_provision_eksekutor_fixture.py','test_dokumen_biaya*.py',
         'test_biaya_review_stream.py','test_biaya_langsung.py','test_biaya_langsung_koreksi.py',
         'test_biaya_duplikat.py','test_biaya_campuran.py','test_biaya_parsial.py',
         'test_otomasi_perusahaan.py','test_berulang_perusahaan.py',
         'test_jurnal_berulang_runner.py','test_biaya_dimuka_runner.py',
         'test_nomor_jurnal.py','test_sumber_nomor_jurnal.py',
         'test_header_navigasi.py','test_list_paging.py','test_shell_stream.py'),
    ),
    (('rebuild/app/tagihan47*.py','rebuild/app/penjualan47*.py','rebuild/app/penjualan_kontrak47.py','rebuild/migrations/004[7-9]_*.sql','rebuild/migrations/005[0-6]_*.sql','rebuild/tools/migrasi_penjualan_utuh.py','rebuild/tools/penjualan_utuh_*.py','rebuild/qa/penjualan47/*'),('test_tagihan47*.py','test_penjualan47*.py','test_penjualan56_operator.py','test_penjualan_kontrak47.py','test_pemesanan_dp47.py','test_pengiriman_invoice_cta.py','test_pengiriman_preview_boundary.py','test_pengiriman_tax54_ui.py')),
    (('rebuild/app/pengiriman*.py','rebuild/migrations/0046_pengiriman.sql','rebuild/qa/pengiriman/*','rebuild/tools/migrasi_pengiriman.py','rebuild/tools/pengiriman_*.py'),('test_pengiriman*.py','test_dp_pemesanan*.py','test_pemesanan*.py','test_penjualan_barang*.py','test_sumber_nomor_jurnal.py','test_nomor_jurnal.py','test_header_navigasi.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/app/dp_pemesanan*.py','rebuild/migrations/0045_dp_pemesanan.sql','rebuild/qa/dp_pemesanan/*','rebuild/tools/migrasi_dp_pemesanan.py','rebuild/tools/dp_pemesanan_*.py'),('test_dp_pemesanan*.py','test_pemesanan*.py','test_penawaran*.py','test_nomor_jurnal.py','test_sumber_nomor_jurnal.py','test_header_navigasi.py','test_shell_stream.py')),
    (('rebuild/app/pemesanan*.py','rebuild/app/komersial_tampilan.py','rebuild/migrations/0044_pemesanan.sql','rebuild/qa/pemesanan/*','rebuild/tools/migrasi_pemesanan.py','rebuild/tests/test_pemesanan*.py'),('test_pemesanan*.py','test_penawaran*.py','test_header_navigasi.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/app/verify_pilot.py','rebuild/app/otomasi_perusahaan_startup41.py'),('test_penawaran_startup.py','test_otomasi_perusahaan.py','test_berulang_perusahaan.py')),
    (('rebuild/app/penawaran*.py','rebuild/migrations/0043_penawaran.sql','rebuild/qa/penawaran/*','rebuild/tools/migrasi_penawaran.py','rebuild/tools/penawaran_*.py','rebuild/tools/maintenance_core.py','rebuild/tests/test_penawaran*.py'),('test_penawaran*.py','test_isian_tanggal.py','test_header_navigasi.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/app/biaya_dimuka*.py','rebuild/app/jadwal_runner.py','rebuild/migrations/*biaya_dimuka.sql','rebuild/tools/migrasi_biaya_dimuka.py','rebuild/tools/migrasi_koreksi_biaya_dimuka.py','rebuild/tools/migrasi_penanggung_biaya_dimuka.py','rebuild/tests/test_biaya_dimuka*.py'),('test_biaya_dimuka*.py','test_jurnal_berulang*.py','test_nomor_jurnal.py','test_sumber_nomor_jurnal.py','test_header_navigasi.py','test_list_paging.py','test_shell_stream.py')),
    (('rebuild/app/header_navigasi.py','rebuild/tests/test_header_navigasi.py'),('test_header_navigasi.py','test_sidebar.py','test_shell_stream.py','test_list_paging.py')),
    (('rebuild/app/navigasi_halaman.py','rebuild/tests/test_navigasi_halaman.py'),('test_navigasi_halaman.py','test_sidebar.py','test_shell_stream.py','test_kas_bank.py','test_produk_stream.py','test_pajak_stream.py','test_kontak_stream.py','test_pembelian_web.py','test_jurnal_umum.py')),
    (('rebuild/app/nomor_jurnal*.py','rebuild/migrations/*nomor_jurnal.sql','rebuild/tools/migrasi_nomor_jurnal.py','rebuild/tests/test_nomor_jurnal.py','rebuild/qa/nomor_jurnal37_pg.py'),('test_nomor_jurnal.py','test_jurnal_umum.py','test_sumber_nomor_jurnal.py','test_buku_besar.py','test_jurnal_berulang*.py','test_dokumen_biaya_koreksi.py','test_pembelian_bayar.py','test_faktur_preview.py','test_kas_bank.py','test_shell_stream.py')),
    (('rebuild/app/buku_besar*.py','rebuild/tests/test_buku_besar.py'),('test_buku_besar.py','test_sumber_nomor_jurnal.py','test_jurnal_umum.py','test_list_paging.py','test_sidebar.py','test_shell_stream.py')),
    (('rebuild/app/list_paging*.py','rebuild/tests/test_list_paging.py'),('test_list_paging.py','test_shell_stream.py','test_jurnal_umum.py','test_sumber_nomor_jurnal.py')),
    (('rebuild/app/jurnal_berulang*.py','rebuild/app/baris_jurnal_ui.py','rebuild/migrations/*jurnal_berulang.sql','rebuild/tools/migrasi_jurnal_berulang.py','rebuild/app/db.py'),('test_jurnal_berulang*.py','test_jurnal_umum.py','test_sidebar.py','test_shell_stream.py')),
    (('rebuild/app/jurnal_umum*.py','rebuild/app/sumber_nomor_jurnal.py','rebuild/migrations/*jurnal_manual.sql','rebuild/tools/migrasi_jurnal_manual.py','rebuild/tests/test_jurnal_umum.py'),('test_jurnal_umum.py','test_sumber_nomor_jurnal.py','test_sidebar.py','test_shell_stream.py')),
    (('rebuild/app/laba_rugi*.py','rebuild/app/isian_tanggal.py','rebuild/tests/test_isian_tanggal.py','rebuild/tests/test_laba_rugi.py','rebuild/qa/laba_rugi/*'),('test_laba_rugi.py','test_isian_tanggal.py','test_shell_stream.py')),
    (('rebuild/app/sumber_biaya.py',),('test_konversi*.py','test_penjualan_barang*.py')),
    (('rebuild/app/penjualan_barang*.py','rebuild/migrations/*faktur_barang.sql','rebuild/tools/migrasi_faktur_barang.py','rebuild/tests/test_penjualan_barang*.py'),('test_penjualan_barang*.py','test_faktur*.py','test_konversi*.py','test_dasar_biaya.py','test_pembelian*.py','test_saldo_awal.py','test_transfer.py','test_shell_stream.py')),
    (('rebuild/app/konversi*.py','rebuild/migrations/*konversi*.sql','rebuild/tools/migrasi_konversi*.py','rebuild/tests/test_konversi*.py','rebuild/tests/cost_oracle29.py'),('test_konversi*.py','test_dasar_biaya.py','test_manufaktur*.py','test_pembelian*.py','test_saldo_awal.py','test_transfer.py','test_shell_stream.py')),
    (('rebuild/app/manufaktur*.py','rebuild/migrations/*manufaktur*.sql','rebuild/tools/migrasi_produk_manufaktur.py','rebuild/tests/test_manufaktur*.py'),('test_manufaktur*.py','test_produk*.py','test_persediaan.py','test_shell_stream.py')),
    (('rebuild/app/pembelian*.py','rebuild/app/utang_pemasok.py','rebuild/app/isian_persediaan.py','rebuild/migrations/*pembelian*.sql','rebuild/tools/migrasi_pembelian*.py','rebuild/tools/pembelian60*.py','rebuild/tests/test_pembelian*.py'),('test_pembelian*.py','test_saldo_awal.py','test_transfer.py','test_shell_stream.py')),
    (('rebuild/app/transfer*.py','rebuild/app/persediaan_form*.py','rebuild/migrations/*transfer*.sql','rebuild/tools/migrasi_transfer*.py','rebuild/tests/test_transfer.py'),('test_transfer.py','test_saldo_awal.py','test_shell_stream.py')),
    (('rebuild/app/sidebar.py','rebuild/app/web.py','rebuild/tests/test_sidebar.py'),('test_sidebar.py','test_shell_stream.py')),
    (('rebuild/app/saldo_awal*.py','rebuild/migrations/*saldo_awal*.sql','rebuild/tools/migrasi_saldo_awal.py','rebuild/tests/test_saldo_awal.py'),('test_saldo_awal.py','test_persediaan.py','test_produk*.py')),
    (('rebuild/app/persediaan*.py','rebuild/migrations/*persediaan.sql','rebuild/tools/migrasi_gudang_profil.py','rebuild/tests/test_persediaan.py'),('test_persediaan.py','test_produk*.py')),
    (('rebuild/app/faktur_jasa*.py','rebuild/app/faktur_koreksi*.py','rebuild/app/faktur_hapus*.py','rebuild/tests/*faktur*.py','rebuild/migrations/*faktur*.sql'),('test_faktur_preview.py','test_faktur_duplikat.py','test_faktur_koreksi.py','test_faktur_hapus.py')),
    (('rebuild/app/dokumen_biaya*.py','rebuild/tests/*dokumen_biaya*.py','rebuild/tests/biaya_review_pg.py'),('test_dokumen_biaya*.py','test_biaya_review_stream.py','test_biaya_langsung.py','test_biaya_duplikat.py')),
    (('rebuild/app/pemulihan_web.py','rebuild/app/web.py','rebuild/app/main.py','rebuild/tests/*pemulihan*.py'),('test_pemulihan.py','test_shell_stream.py','test_kas_bank.py')),
    (('rebuild/app/biaya_terutang*.py','rebuild/tests/test_biaya_terutang*.py'),('test_biaya_terutang*.py',)),
    (('rebuild/app/kontak*.py','rebuild/tests/test_kontak*.py'),('test_kontak*.py',)),
    (('rebuild/app/produk*.py','rebuild/tests/test_produk*.py'),('test_produk*.py',)),
    (('rebuild/app/pajak*.py','rebuild/tests/test_pajak*.py'),('test_pajak*.py',)),
    (('rebuild/app/kas_bank.py','rebuild/app/biaya_nav.py'),('test_kas_bank.py',)),
    (('rebuild/tools/stage_config.py','rebuild/tools/orchestrate_release.py','rebuild/start.py','rebuild/pg-start.sh','rebuild/Dockerfile*','railway*.json','rebuild/railway*.json'),('test_stage_config.py','test_orchestrate_release.py')),
)


def plan(paths,root):
    paths=sorted(set(paths));patterns={'test_ci_targeted.py'}
    for globs,tests in RULES:
        if any(fnmatch(path,pattern) for path in paths for pattern in globs):patterns.update(tests)
    tests=set()
    for pattern in patterns:
        tests.update(p.relative_to(root).as_posix() for p in (root/'rebuild/tests').glob(pattern) if '_pg' not in p.stem)
    tests.update(p for p in paths if p.startswith('rebuild/tests/test_') and p.endswith('.py') and '_pg' not in Path(p).stem and (root/p).is_file())
    # This note cannot authorize or start a full run. A manual user command is still required.
    integration_risk=any(p.startswith(('backend/migrations/','backend/src/','frontend/src/','contracts/openapi/','rebuild/app/','rebuild/migrations/','rebuild/tools/','.github/workflows/','rebuild/qa/aset_tetap/formal64/','rebuild/qa/ppn_aset66/','rebuild/qa/pengadaan67/'))
                         or any(fnmatch(p,g) for g in ('rebuild/start.py','rebuild/pg-start.sh','rebuild/Dockerfile*','railway*.json','rebuild/railway*.json','rebuild/requirements.txt'))
                         or (p.startswith('rebuild/tests/') and (not Path(p).name.startswith('test_') or '_pg' in Path(p).stem)) for p in paths)
    syntax=[p for p in paths if p.startswith('rebuild/') and p.endswith('.py') and (root/p).is_file()]
    return dict(paths=paths,syntax=syntax,tests=sorted(tests),full_ci='NOT RUN',integration_review_needed=integration_risk,
                excluded=['PostgreSQL','Chromium','migration/restore','full suite'])


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--base',required=True);parser.add_argument('--head',required=True);args=parser.parse_args()
    if not all(re.fullmatch('[0-9a-f]{40}',x) for x in (args.base,args.head)):raise SystemExit('Exact base/head SHA40 required')
    root=Path(__file__).resolve().parents[2]
    actual=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if actual!=args.head:raise SystemExit('Checkout must match the exact pull-request head SHA')
    paths=subprocess.check_output(['git','diff','--name-only','-z',args.base,args.head],cwd=root).decode().split('\0')
    result=plan([p for p in paths if p],root)
    print(json.dumps(result,indent=2),flush=True)
    for name in result['syntax']:
        path=(root/name).resolve()
        if not path.is_relative_to(root/'rebuild'):raise SystemExit('Changed Python source must stay inside rebuild')
        ast.parse(path.read_text(),filename=name)
    summary=os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary,'a') as out:
            out.write('## Targeted units only\nFull CI **NOT RUN**. PostgreSQL, Chromium, migration and restore are excluded.\n')
            out.write('Syntax-only files:\n'+''.join('- `'+p+'`\n' for p in result['syntax']))
            out.write('Selected unit files:\n'+''.join('- `'+p+'`\n' for p in result['tests']))
            if result['integration_review_needed']:out.write('\nIntegration/release coverage remains pending; this result is not a full-suite pass.\n')
    for name in result['tests']:
        path=(root/name).resolve()
        if not path.is_relative_to(root/'rebuild/tests') or path.name.startswith('test_') is False or '_pg' in path.stem:
            raise SystemExit('Only bounded unit-test entry points are allowed')
        subprocess.run([sys.executable,'-B',str(path)],cwd=root,check=True)


if __name__=='__main__':main()
