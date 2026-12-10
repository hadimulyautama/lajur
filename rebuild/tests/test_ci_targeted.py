"""CI policy: preserve the full suite, never auto-run it or disguise targeted units as full."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import unittest
from unittest.mock import patch
import os
import yaml

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('ci_targeted',ROOT/'rebuild/tools/ci_targeted.py')
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)


def workflow(name):
    return yaml.load((ROOT/'.github/workflows'/name).read_text(),Loader=yaml.BaseLoader)


class CIPolicy(unittest.TestCase):
    def test_single_payment73_is_bounded_and_keeps_affected_readers(self):
        for path in ('backend/migrations/0073_payment_correction_core.sql','rebuild/app/payment_correction_startup73.py','rebuild/tools/payment_correction73_source.py'):
            selected=policy.plan([path],ROOT)
            for name in ('test_payment_correction_startup73.py','test_supplier_money_read71.py','test_aset_reader72.py','test_pembelian_bayar.py'):
                self.assertIn('rebuild/tests/'+name,selected['tests'])
            self.assertEqual(selected['full_ci'],'NOT RUN')
            self.assertTrue(selected['integration_review_needed'])
            self.assertFalse(any('_pg' in Path(name).stem for name in selected['tests']))

    def test_supplier_lots_package_keeps_targeted_boundary(self):
        for path,expected in (
            ('rebuild/app/supplier_money_api.py',('test_supplier_money_ingress.py','test_supplier_money_read71.py','test_pembelian_bayar.py')),
            ('backend/migrations/0072_physical_lots_mirror.sql',('test_lot_startup72.py','test_lot_conversion_ingress.py','test_package72_tools.py')),
        ):
            with self.subTest(path=path):
                selected=policy.plan([path],ROOT)
                for name in expected:
                    self.assertIn('rebuild/tests/'+name,selected['tests'])
                self.assertEqual(selected['full_ci'],'NOT RUN')
                self.assertFalse(any('_pg' in Path(name).stem for name in selected['tests']))
                self.assertIn('migration/restore',selected['excluded'])
                self.assertTrue(selected['integration_review_needed'])

    def test_goods67_selects_adapter_shared_asset_stock_and_ui_without_full_suite(self):
        for path in ('rebuild/app/pengadaan67.py','rebuild/migrations/0067_pengadaan_barang_komersial.sql','rebuild/tools/pengadaan67_source.py','rebuild/qa/pengadaan67/barang_helpers.sql'):
            with self.subTest(path=path):
                result=policy.plan([path],ROOT)
                for name in ('test_pengadaan67.py','test_pengadaan67_web.py','test_pengadaan_startup67.py','test_pembelian_ppn_aset66.py','test_aset_susut62_runner.py','test_daftar_transaksi_mobile70.py'):
                    self.assertIn('rebuild/tests/'+name,result['tests'])
                self.assertEqual(result['full_ci'],'NOT RUN')
                self.assertTrue(result['integration_review_needed'])
                self.assertFalse(any('_pg' in Path(name).stem for name in result['tests']))

    def test_purchaseVAT66_selects_both_asset_and_stock_engines_without_full_suite(self):
        for path in ('rebuild/migrations/0066_ppn_pembelian_aset.sql','rebuild/tools/aset66_maintenance.py','rebuild/tools/ppn_aset66_source.py','rebuild/qa/ppn_aset66/shared_tax.sql'):
            with self.subTest(path=path):
                selected=policy.plan([path],ROOT)
                for name in ('test_pembelian_ppn_aset66.py','test_pembelian_ppn_aset66_tampilan.py','test_pembelian_ppn60.py','test_aset66_maintenance.py','test_aset_susut62_runner.py'):
                    self.assertIn('rebuild/tests/'+name,selected['tests'])
                self.assertEqual(selected['full_ci'],'NOT RUN')
                self.assertTrue(selected['integration_review_needed'])
                self.assertFalse(any('_pg' in Path(name).stem for name in selected['tests']))

    def test_dependency64_migration_and_operator_select_asset_checks_without_full_suite(self):
        for path in('rebuild/migrations/0064_dependensi_pengakuan_aset.sql','rebuild/tools/aset64_maintenance.py','rebuild/qa/aset_tetap/formal64/probe_public64.py'):
            with self.subTest(path=path):
                result=policy.plan([path],ROOT)
                for name in('test_aset_dependency64.py','test_aset64_operator.py','test_aset63_operator.py','test_aset_reader72.py'):
                    self.assertIn('rebuild/tests/'+name,result['tests'])
                self.assertEqual(result['full_ci'],'NOT RUN')
                self.assertTrue(result['integration_review_needed'])
                self.assertFalse(any('_pg' in Path(name).stem for name in result['tests']))
    def test_bank61_selects_reader_operator_and_affected_reports_without_full_ci(self):
        result=policy.plan(['rebuild/migrations/0061_rekonsiliasi_bank_manual.sql'],ROOT)
        for name in('test_rekonsiliasi_startup61.py','test_rekonsiliasi_wiring61.py','test_rekonsiliasi61_operator.py','test_role_login_gate.py','test_kas_bank.py','test_neraca_saldo.py','test_cetak_biaya_data.py'):
            self.assertIn('rebuild/tests/'+name,result['tests'])
        self.assertEqual(result['full_ci'],'NOT RUN')
        self.assertTrue(result['integration_review_needed'])
        self.assertFalse(any('_pg' in Path(name).stem for name in result['tests']))

    def test_full_suite_has_only_manual_trigger_and_exact_target(self):
        full=workflow('lajur-full.yml')
        self.assertEqual(set(full['on']),{'workflow_dispatch'})
        self.assertEqual(full['permissions'],{'contents':'read'})
        self.assertEqual(set(full['on']['workflow_dispatch']['inputs']),{'expected_sha','authorization'})
        self.assertEqual(full['jobs']['full']['needs'],'verify')
        self.assertNotIn('services',full['jobs']['verify'])
        self.assertIn("sha==os.environ['GITHUB_SHA']",full['jobs']['verify']['steps'][0]['run'])
        checkout=full['jobs']['full']['steps'][0]
        self.assertEqual(checkout['with']['ref'],'${{ inputs.expected_sha }}')
        gate=full['jobs']['journal']
        self.assertEqual(gate['if'],'always()')
        self.assertEqual(set(gate['needs']),{'verify','full'})
        self.assertIn("v['result']=='success'",gate['steps'][0]['run'])
        self.assertFalse((ROOT/'.github/workflows/lajur-jurnal.yml').exists())

    def test_targeted_units_have_no_browser_and_workflow_has_no_full_fallback(self):
        target=workflow('lajur-targeted.yml')
        self.assertEqual(set(target['on']),{'pull_request'})
        self.assertNotIn('journal',target['jobs'])
        self.assertEqual(target['permissions'],{'contents':'read'})
        text=(ROOT/'.github/workflows/lajur-targeted.yml').read_text()
        self.assertNotIn('services:',text)
        self.assertNotIn('workflow_dispatch',text)
        self.assertNotIn('playwright',str(target['jobs']['targeted-units']))
        self.assertEqual(set(target['jobs']),{'targeted-units','sales-ui'})
        self.assertNotIn('faktur_preview_pg.py',text)

    def test_sales_ui_job_is_explicit_bounded_and_not_a_full_suite(self):
        target=workflow('lajur-targeted.yml');job=target['jobs']['sales-ui']
        self.assertEqual(job['runs-on'],'ubuntu-24.04')
        self.assertEqual(job['timeout-minutes'],'5')
        self.assertNotIn('services',job)
        self.assertNotIn('continue-on-error',job)
        for step in job['steps']:self.assertNotIn('continue-on-error',step)
        checkout,scope,install,run,artifact=job['steps']
        self.assertEqual(checkout['uses'],'actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683')
        self.assertEqual(checkout['with']['ref'],'${{ github.event.pull_request.head.sha }}')
        self.assertEqual(checkout['with']['persist-credentials'],'false')
        self.assertEqual(scope['id'],'sales-scope')
        for step in (install,run):
            self.assertEqual(step['if'],"steps.sales-scope.outputs.run == 'true'")
            self.assertNotIn('continue-on-error',step)
        self.assertIn('playwright==1.56.0',install['run'])
        self.assertIn('rebuild/qa/penjualan_ux/run.py --repo "$GITHUB_WORKSPACE"',run['run'])
        self.assertNotIn('unittest discover',run['run'])
        self.assertNotIn('lajur-full',str(job))
        self.assertNotIn('secrets.',str(job))
        self.assertNotIn('railway',str(job))
        self.assertEqual(artifact['uses'],'actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02')
        self.assertEqual(artifact['with']['retention-days'],'3')
        self.assertEqual(artifact['if'],"always() && steps.sales-scope.outputs.run == 'true'")

    def test_sales_ui_scope_selects_presentation_and_never_falls_back_to_all(self):
        target=workflow('lajur-targeted.yml');scope=target['jobs']['sales-ui']['steps'][1]
        script=scope['run'];self.assertTrue(script.startswith("python3 - <<'PY_SCOPE'\n"))
        code=script.split('\n',1)[1].rsplit('PY_SCOPE',1)[0]
        base,head='a'*40,'b'*40
        cases=[('rebuild/app/penjualan_navigasi.py',True),('rebuild/qa/penjualan_ux/run.py',True),
               ('rebuild/app/biaya_terutang.py',False),('rebuild/migrations/0042_berulang_perusahaan.sql',False),('README.md',False)]
        for name,wanted in cases:
            with self.subTest(path=name),TemporaryDirectory() as temp:
                output=Path(temp)/'scope-output'
                def git(args,**kwargs):
                    if args==['git','rev-parse','HEAD']:return head+'\n'
                    self.assertEqual(args,['git','diff','--name-only','-z',base,head]);return (name+'\0').encode()
                with patch.dict(os.environ,{'BASE_SHA':base,'HEAD_SHA':head,'GITHUB_OUTPUT':str(output)}),patch('subprocess.check_output',side_effect=git):
                    exec(compile(code,'sales-ui-scope','exec'),{})
                self.assertEqual(output.read_text(),'run='+str(wanted).lower()+'\n')

    def test_profit_loss_selects_only_report_and_stream_units(self):
        selected=policy.plan(['rebuild/app/laba_rugi.py'],ROOT)
        self.assertIn('rebuild/tests/test_laba_rugi.py',selected['tests'])
        self.assertIn('rebuild/tests/test_shell_stream.py',selected['tests'])
        self.assertEqual(selected['full_ci'],'NOT RUN')
        self.assertTrue(all('_pg' not in name for name in selected['tests']))
        self.assertIn('rebuild/tests/test_laba_rugi.py',policy.plan(['rebuild/qa/laba_rugi/oracle.json'],ROOT)['tests'])

    def test_invoice_paths_select_amount_units_not_postgres_harness(self):
        selected=policy.plan(['rebuild/app/faktur_jasa_preview.py','rebuild/tests/faktur_preview_pg.py'],ROOT)
        self.assertIn('rebuild/tests/test_faktur_preview.py',selected['tests'])
        self.assertTrue(all('_pg' not in p for p in selected['tests']))
        self.assertEqual(selected['full_ci'],'NOT RUN')
        self.assertTrue(selected['integration_review_needed'])

    def test_sales56_facade_and_migration_select_only_focused_units(self):
        for name in('rebuild/app/penjualan47_api.py','rebuild/migrations/0056_penjualan_entrypoint.sql','rebuild/tools/penjualan_utuh_maintenance.py'):
            with self.subTest(path=name):
                selected=policy.plan([name],ROOT)
                self.assertIn('rebuild/tests/test_penjualan47_api.py',selected['tests'])
                self.assertIn('rebuild/tests/test_penjualan56_operator.py',selected['tests'])
                self.assertIn('rebuild/tests/test_tagihan47_eligibility56.py',selected['tests'])
                self.assertTrue(all('_pg'not in p for p in selected['tests']))
                self.assertEqual(selected['full_ci'],'NOT RUN')
                self.assertIn('PostgreSQL',selected['excluded'])

    def test_stock_sql_selects_bounded_units_without_integration_fallback(self):
        selected=policy.plan(['rebuild/migrations/0023_saldo_awal_stok.sql'],ROOT)
        self.assertIn('rebuild/tests/test_saldo_awal.py',selected['tests'])
        self.assertIn('rebuild/tests/test_persediaan.py',selected['tests'])
        self.assertTrue(all('_pg' not in name for name in selected['tests']))
        self.assertEqual(selected['full_ci'],'NOT RUN')

    def test_sidebar_change_selects_bounded_rendering_checks(self):
        selected=policy.plan(['rebuild/app/sidebar.py'],ROOT)
        self.assertIn('rebuild/tests/test_sidebar.py',selected['tests'])
        self.assertIn('rebuild/tests/test_shell_stream.py',selected['tests'])
        self.assertTrue(all('_pg' not in p for p in selected['tests']))
        self.assertEqual(selected['full_ci'],'NOT RUN')

    def test_sql_only_change_requires_manual_coverage_without_running_it(self):
        selected=policy.plan(['rebuild/migrations/0099_future.sql'],ROOT)
        self.assertEqual(selected['tests'],['rebuild/tests/test_ci_targeted.py'])
        self.assertTrue(selected['integration_review_needed'])
        self.assertEqual(selected['excluded'],['PostgreSQL','Chromium','migration/restore','full suite'])

    def test_startup_config_and_migrator_paths_are_visible_risks(self):
        target=workflow('lajur-targeted.yml')['on']['pull_request']['paths']
        paths=['rebuild/start.py','rebuild/pg-start.sh','rebuild/Dockerfile.pg-runtime',
               'rebuild/tools/migrasi_faktur_jasa.py','rebuild/tools/stage_config.py','railway.json','railway-pg.json','rebuild/railway-pg.json','rebuild/tests/fixture_launcher.py']
        from fnmatch import fnmatch
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue(any(fnmatch(path,g) for g in target))
                selected=policy.plan([path],ROOT)
                self.assertTrue(selected['integration_review_needed'])
                self.assertEqual(selected['full_ci'],'NOT RUN')
        self.assertIn('rebuild/tests/test_stage_config.py',policy.plan(['rebuild/tools/stage_config.py'],ROOT)['tests'])

    def test_unknown_python_model_gets_syntax_check_without_execution(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);app=root/'rebuild/app';app.mkdir(parents=True)
            (app/'future_model.py').write_text('raise AssertionError("must not execute")')
            selected=policy.plan(['rebuild/app/future_model.py'],root)
            self.assertEqual(selected['syntax'],['rebuild/app/future_model.py'])
            self.assertEqual(selected['tests'],[])
            self.assertTrue(selected['integration_review_needed'])

    def test_mobile_and_vat70_select_relevant_units_without_full_fallback(self):
        expected={
            'rebuild/app/daftar_transaksi_mobile.py':('test_riwayat_mobile70.py','test_master_audit70.py','test_laba_rugi_mobile70.py','test_header_context70.py'),
            'rebuild/app/biaya_berulang59_preview.py':('test_biaya70_preview.py','test_biaya70_web.py','test_biaya_berulang59_source.py'),
            'rebuild/tools/biaya70_maintenance.py':('test_biaya70_operator.py',),
        }
        for path,names in expected.items():
            selected=policy.plan([path],ROOT)
            for name in names:self.assertIn('rebuild/tests/'+name,selected['tests'])
            self.assertEqual(selected['full_ci'],'NOT RUN')
            self.assertTrue(all('_pg'not in p for p in selected['tests']))
            self.assertTrue(selected['integration_review_needed'])

    def test_new_unit_file_is_selected_without_a_global_suite_fallback(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);tests=root/'rebuild/tests';tests.mkdir(parents=True)
            (tests/'test_new_feature.py').write_text('')
            (tests/'test_new_feature_pg.py').write_text('')
            selected=policy.plan(['rebuild/tests/test_new_feature.py','rebuild/tests/test_new_feature_pg.py'],root)
            self.assertEqual(selected['tests'],['rebuild/tests/test_new_feature.py'])

    def test_expense69_and58_paths_select_new_and_ordinary_expense_units(self):
        paths=('rebuild/app/biaya69_tampilan.py','rebuild/app/biaya_berulang58_runner.py',
               'rebuild/app/biaya_lunas57_startup.py','rebuild/app/dokumen_biaya_daftar.py',
               'rebuild/app/biaya_request_family.py',
               'rebuild/migrations/0057_biaya_lunas.sql','rebuild/migrations/0058_biaya_berulang.sql',
               'rebuild/tools/biaya69_bundle.py','rebuild/tools/provision_eksekutor_perusahaan.py')
        expected=('test_biaya69_client.py','test_biaya_berulang58_source.py','test_biaya_request_family.py',
                  'test_biaya_berulang58_runner.py','test_biaya_berulang58_web.py',
                  'test_biaya_lunas57.py','test_provision_eksekutor_fixture.py',
                  'test_dokumen_biaya_daftar.py','test_biaya_parsial.py',
                  'test_biaya_campuran.py','test_biaya_langsung_koreksi.py',
                  'test_jurnal_berulang_runner.py','test_otomasi_perusahaan.py',
                  'test_shell_stream.py','test_list_paging.py')
        unrelated=('test_penjualan47_api.py','test_konversi.py','test_pembelian_web.py',
                   'test_kontak.py','test_laba_rugi.py')
        for path in paths:
            with self.subTest(path=path):
                selected=policy.plan([path],ROOT)
                for name in expected:self.assertIn('rebuild/tests/'+name,selected['tests'])
                for name in unrelated:self.assertNotIn('rebuild/tests/'+name,selected['tests'])
                self.assertEqual(selected['full_ci'],'NOT RUN')
                self.assertTrue(selected['integration_review_needed'])
                self.assertTrue(all('_pg'not in p for p in selected['tests']))
                self.assertIn('PostgreSQL',selected['excluded'])
                self.assertIn('migration/restore',selected['excluded'])
                self.assertIn('full suite',selected['excluded'])

    def test_expense58_unit_delta_stays_feature_scoped_no_generic_test_glob(self):
        selected=policy.plan(['rebuild/tests/test_biaya_berulang58_source.py'],ROOT)
        self.assertIn('rebuild/tests/test_biaya_berulang58_form.py',selected['tests'])
        self.assertIn('rebuild/tests/test_biaya_langsung.py',selected['tests'])
        self.assertNotIn('rebuild/tests/test_biaya_dimuka.py',selected['tests'])
        self.assertNotIn('rebuild/tests/test_produk.py',selected['tests'])
        from fnmatch import fnmatch
        rules=[tests for globs,tests in policy.RULES
               if any(fnmatch('rebuild/app/biaya_berulang58_runner.py',g)for g in globs)]
        self.assertEqual(len(rules),1)
        for pattern in rules[0]:
            self.assertNotIn(pattern,('*.py','test_*.py','test_biaya*.py'))
        self.assertEqual(selected['full_ci'],'NOT RUN')

    def test_asset_successor_stays_scoped_and_retains_separate_native_gates(self):
        for path in ('rebuild/app/aset_gate62.py','rebuild/app/aset_susut62_runner.py','rebuild/migrations/0063_otomasi_aset.sql','rebuild/tools/aset63_maintenance.py'):
            with self.subTest(path=path):
                selected=policy.plan([path],ROOT)
                for name in ('test_aset_backend62.py','test_aset_calendar63.py','test_aset_susut62_runner.py','test_aset_reader72.py','test_rekonsiliasi_gate61.py'):
                    self.assertIn('rebuild/tests/'+name,selected['tests'])
                self.assertNotIn('rebuild/tests/test_konversi.py',selected['tests'])
                self.assertNotIn('rebuild/tests/test_produk.py',selected['tests'])
                self.assertEqual(selected['full_ci'],'NOT RUN')
                self.assertTrue(selected['integration_review_needed'])
                self.assertEqual(selected['excluded'],['PostgreSQL','Chromium','migration/restore','full suite'])

    def test_expense58_shared_nonce_guards_keep_native_coverage_pending(self):
        selected=policy.plan(['rebuild/migrations/0058_biaya_berulang.sql'],ROOT)
        self.assertTrue(selected['integration_review_needed'])
        self.assertIn('rebuild/tests/test_biaya_berulang58_source.py',selected['tests'])
        self.assertNotIn('rebuild/qa/biaya69/biaya57_pg.py',selected['tests'])
        self.assertEqual(selected['full_ci'],'NOT RUN')
        self.assertEqual(selected['excluded'],['PostgreSQL','Chromium','migration/restore','full suite'])



if __name__=='__main__':unittest.main()
