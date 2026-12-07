"""Pure/static contract checks; no PostgreSQL, server, or external packages."""
import ast
from contextvars import ContextVar
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

APP = Path(__file__).resolve().parents[1] / 'app'
ACTIVE = " AND NOT EXISTS(SELECT FROM lajur.penghapusan_biaya hapus WHERE hapus.perusahaan_id=d.perusahaan_id AND hapus.akar_id=coalesce(prev.akar_id,d.id)) "


def read_module():
    """Load actual list/SQL helpers without importing ASGI or DB libraries."""
    package = ModuleType('expense_readmodel_contract')
    package.__path__ = []
    modules = {package.__name__: package}
    gates = {}
    for alias in ('dokumen_biaya_hapus_gate', 'dokumen_biaya_koreksi_gate',
                  'dokumen_biaya_parsial_gate', 'koreksi_item_gate', 'biaya_berulang58_gate'):
        mod = ModuleType(package.__name__ + '.' + alias)
        mod.installed = Mock(return_value=True)
        mod.ready = Mock(return_value=True)
        gates[alias] = mod
        setattr(package,alias,mod)
        modules[mod.__name__] = mod
    gates['dokumen_biaya_hapus_gate'].active_filter = Mock(return_value=ACTIVE)
    gates['dokumen_biaya_parsial_gate'].execute = Mock()
    paging = ModuleType(package.__name__ + '.list_paging')
    paging.__dict__.update(re=re, _current=ContextVar('readmodel_test_size', default=SimpleNamespace(size=50)))
    tree = ast.parse((APP / 'list_paging.py').read_text())
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in ('size', 'offset', 'sql')]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP / 'list_paging.py'), 'exec'), paging.__dict__)
    modules[paging.__name__] = paging
    name = package.__name__ + '.dokumen_biaya_daftar'
    spec = spec_from_file_location(name, APP / 'dokumen_biaya_daftar.py')
    model = module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(model)
    return model, gates, paging, modules


class ExpenseListContract(unittest.TestCase):
    def setUp(self):
        self.model, self.gates, self.paging, modules = read_module()
        namespace = patch.dict(sys.modules, modules)
        namespace.start()
        self.addCleanup(namespace.stop)
        self.partial = self.gates['dokumen_biaya_parsial_gate']
        self.conn = object()

    def test_anchored_status_uses_effective_item_payment_and_cash_counts_paid(self):
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn, status='sebagian')
        query, args = self.partial.execute.call_args.args[1:]
        self.assertIn("WHEN i.mode_bayar='langsung' THEN i.jumlah ELSE i.dibayar", query)
        self.assertIn("WHEN i.mode_bayar='terutang' THEN i.jumlah-i.dibayar ELSE 0", query)
        self.assertNotIn('FROM lajur.pembayaran_item_biaya', query)
        self.assertEqual(args[1], 'sebagian')

    def test_current_leaf_and_deleted_root_excluded_independent_of_write_flags(self):
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn)
        query = self.partial.execute.call_args.args[1]
        self.assertIn('nxt.asal_id)=(d.perusahaan_id,d.id)', query)
        self.assertIn(ACTIVE, query)
        self.assertIn('akar.nomor nomor', query)
        self.assertIn("WHEN NOT d.is_posted THEN 'draf'", query)
        self.assertIn("WHEN coalesce(s.sisa,0)=0 THEN 'lunas'", query)
        self.assertIn("WHEN coalesce(s.dibayar,0)>0 THEN 'sebagian'", query)

    def test_every_filter_precedes_limit_and_search_uses_all_names(self):
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn, 'penerima ketiga', 'belum', 3,
                        mulai='2026-12-01', sampai='2026-12-31',
                        penerima='12345678-1234-4234-8234-123456789abc', urut='jumlah_desc')
        query, args = self.partial.execute.call_args.args[1:]
        self.assertEqual(args, ('penerima ketiga', 'belum', date(2026,12,1), date(2026,12,31),
                                '12345678-1234-4234-8234-123456789abc', 'semua', 100))
        limit = query.index('LIMIT')
        for clause in ("f.status='semua'", 'f.penerima=ANY(d.penerima_ids)',
                       'd.semua_penerima', 'd.tanggal>=f.mulai', 'd.tanggal<=f.sampai'):
            self.assertLess(query.index(clause), limit)
        self.assertIn("array_to_string(o.nama[1:2],', ')", query)
        self.assertIn("array_to_string(o.nama,', '),'') semua_penerima", query)
        self.assertIn('ORDER BY d.total DESC,d.tanggal DESC,d.id', query)

    def test_all_server_page_sizes_and_single_sentinel(self):
        for size in (10,20,50,100):
            with self.subTest(size=size):
                token = self.paging._current.set(SimpleNamespace(size=size))
                try:
                    self.partial.execute.return_value.fetchall.return_value = []
                    self.model.load(self.conn, page=2)
                    query, args = self.partial.execute.call_args.args[1:]
                    self.assertRegex(query, r'LIMIT ' + str(size+1) + r' OFFSET %s')
                    self.assertEqual(args[-1], size)
                    self.assertEqual(query.count('LIMIT'), 1)
                finally:
                    self.paging._current.reset(token)

    def test_rows_have_declared_ten_column_projection_and_no_n_plus_one(self):
        rows = [(str(i),'B-'+str(i),date(2026,12,6),'ref',2,15000,True,'A, B',5000,10000)
                for i in range(51)]
        self.partial.execute.return_value.fetchall.return_value = rows
        self.assertIs(self.model.load(self.conn), rows)
        self.partial.execute.assert_called_once()
        query = self.partial.execute.call_args.args[1]
        self.assertIn('SELECT d.id,d.nomor,d.tanggal,d.referensi,d.n,d.total,d.is_posted,d.penerima,d.dibayar,d.sisa', query)
        self.assertIn('GROUP BY i.perusahaan_id,i.dokumen_id', query)

    def test_legacy_schema_avoids_missing_correction_and_anchor_columns(self):
        for gate in self.gates.values():
            gate.installed.return_value = False
        self.gates['dokumen_biaya_hapus_gate'].active_filter.return_value = ''
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn)
        query = self.partial.execute.call_args.args[1]
        self.assertNotIn('lajur.koreksi_dokumen_biaya', query)
        self.assertNotIn('lajur.koreksi_pembayaran_item', query)
        self.assertNotIn('i.dibayar', query)
        self.assertIn('sum(p.jumlah) dibayar', query)
        self.assertIn('bayar.dibayar', query)
        self.assertIn('d.nomor nomor', query)

    def test_legacy_effective_payment_excludes_reversal_when_installed(self):
        self.partial.installed.return_value = False
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn)
        query = self.partial.execute.call_args.args[1]
        self.assertIn('lajur.koreksi_pembayaran_item k', query)
        self.assertIn('(k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)', query)

    def test_deleted_schema_without_lineage_fails_closed(self):
        self.gates['dokumen_biaya_koreksi_gate'].installed.return_value = False
        with self.assertRaises(RuntimeError):
            self.model.load(self.conn)
        self.partial.execute.assert_not_called()

    def test_untrusted_filters_and_order_rejected_before_db(self):
        invalid = (
            dict(q='a'*101), dict(q='x\n'), dict(status='paid'),
            dict(status=['semua']), dict(jenis='biaya'), dict(jenis=['semua']), dict(page=0), dict(page=True),
            dict(mulai='2026-12-40'), dict(sampai='20261231'),
            dict(mulai='2026-12-31', sampai='2026-12-01'),
            dict(penerima='not-a-uuid'), dict(urut='tanggal_desc; DROP TABLE x'),
        )
        for values in invalid:
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.model.load(self.conn, **values)
        for gate in self.gates.values():
            gate.installed.assert_not_called()
        self.gates['dokumen_biaya_hapus_gate'].active_filter.assert_not_called()
        self.partial.execute.assert_not_called()

    def test_sql_characters_stay_bound_data(self):
        text = "'; DELETE FROM lajur.draf_dokumen_biaya; --"
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn, q=text)
        query, args = self.partial.execute.call_args.args[1:]
        self.assertNotIn(text, query)
        self.assertEqual(args[0], text)
        self.assertEqual(query.count('%s'), 7)

    def test_query_has_only_read_ctes_no_mutation_or_new_access(self):
        self.partial.execute.return_value.fetchall.return_value = []
        self.model.load(self.conn)
        query = self.partial.execute.call_args.args[1]
        self.assertNotRegex(query.upper(), r'\b(INSERT|UPDATE|DELETE|GRANT|REVOKE|CREATE|SET ROLE|TRUNCATE)\b')
        self.assertNotIn('FOR UPDATE', query)
        self.assertNotIn('FOR SHARE', query)

    def test_date_objects_and_uuid_are_explicitly_normalized(self):
        person = UUID('12345678-1234-4234-8234-123456789abc')
        values = self.model._filters('', 'draf', 1, date(2026,1,1), None, person, 'nomor_asc')
        self.assertEqual(values, ('','draf',date(2026,1,1),None,str(person),'semua',0))


    def test_typed_origin_joins_original_root_per_company_not_text(self):
        self.partial.execute.return_value.fetchall.return_value=[]
        self.model.load(self.conn,jenis='berulang')
        query,args=self.partial.execute.call_args.args[1:]
        self.assertIn('LEFT JOIN lajur.asal_biaya_berulang58 asal58',query)
        self.assertIn('(asal58.perusahaan_id,asal58.dokumen_akar_id)=(d.perusahaan_id,coalesce(prev.akar_id,d.id))',query)
        self.assertIn('asal58.jadwal_akar_id,asal58.versi_id,asal58.ordinal',query)
        self.assertIn('d.penerima,d.dibayar,d.sisa,\n      d.jadwal_akar_id,d.versi_id,d.ordinal',query)
        self.assertNotRegex(query,r"(?:nomor|referensi)\s+(?:LIKE|ILIKE)")
        self.assertNotIn("'BB-'",query)
        self.assertEqual(args[-2:],['berulang',0]if isinstance(args,list)else('berulang',0))
        self.assertEqual(query.count('%s'),len(args))
        self.gates['biaya_berulang58_gate'].ready.assert_called_once_with(self.conn)

    def test_each_origin_filter_is_bound_and_applied_before_server_limit(self):
        for kind in('semua','sekali','berulang'):
            self.model.load(self.conn,jenis=kind,page=3)
            query,args=self.partial.execute.call_args.args[1:]
            self.assertEqual(args[-2],kind);self.assertEqual(args[-1],100)
            for clause in("f.jenis='semua'","f.jenis='berulang' AND d.jadwal_akar_id IS NOT NULL","f.jenis='sekali' AND d.jadwal_akar_id IS NULL"):
                self.assertLess(query.index(clause),query.index('LIMIT'))

    def test_absent58_never_reads_new_table_and_supplies_typed_nulls(self):
        gate=self.gates['biaya_berulang58_gate'];gate.installed.return_value=False
        self.model.load(self.conn,jenis='berulang')
        query,args=self.partial.execute.call_args.args[1:]
        self.assertNotIn('lajur.asal_biaya_berulang58',query)
        self.assertIn('NULL::uuid jadwal_akar_id,NULL::uuid versi_id,NULL::integer ordinal',query)
        self.assertIn("f.jenis='berulang' AND d.jadwal_akar_id IS NOT NULL",query)
        self.assertEqual(args[-2],'berulang')
        gate.ready.assert_not_called()

    def test_partial58_fails_closed_before_main_query(self):
        self.gates['biaya_berulang58_gate'].ready.return_value=False
        with self.assertRaisesRegex(RuntimeError,'Biaya Berulang'):
            self.model.load(self.conn)
        self.partial.execute.assert_not_called()

    def test_original_ten_columns_keep_position_with_three_origin_columns_appended(self):
        base=('doc','BC-1',date(2026,12,7),'ref',2,15000,True,'A, B',5000,10000)
        rows=[base+('schedule','version',3),base+(None,None,None)]
        self.partial.execute.return_value.fetchall.return_value=rows
        result=self.model.load(self.conn)
        self.assertIs(result,rows);self.assertEqual(result[0][:10],base)
        query=self.partial.execute.call_args.args[1]
        projection=query.split('    SELECT d.id,d.nomor,d.tanggal',1)[1].split('    FROM posisi',1)[0]
        columns=('d.id,d.nomor,d.tanggal'+projection).replace('\n','').replace(' ','').split(',')
        self.assertEqual(columns,['d.id','d.nomor','d.tanggal','d.referensi','d.n','d.total','d.is_posted','d.penerima','d.dibayar','d.sisa','d.jadwal_akar_id','d.versi_id','d.ordinal'])


if __name__ == '__main__':
    unittest.main()
