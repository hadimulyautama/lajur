"""Read query/DTO contracts; mock cursors only, no DB or privilege changes."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID
import re,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_read as read,biaya_berulang58_form as form,list_paging as paging
ROOT='10000000-0000-0000-0000-000000000001'
PERSON='20000000-0000-0000-0000-000000000001'

class RecurringRead58(unittest.TestCase):
    def setUp(self):self.conn=Mock()
    def query(self):return self.conn.execute.call_args.args

    def test_listing_returns_supplied_json_and_binds_filters_before_limit(self):
        states=[dict(status='aktif',jadwal=dict(akar_id=ROOT))]
        self.conn.execute.return_value.fetchall.return_value=[(s,)for s in states]
        self.assertEqual(read.listing(self.conn,q='Sewa',status='tertahan',page=2),states)
        query,args=self.query();self.assertEqual(args,('Sewa','Sewa','tertahan','tertahan',50))
        self.assertEqual(query.count('%s'),len(args))
        self.assertLess(query.index("s.value->>'status'=%s"),query.index('LIMIT'))
        self.assertLess(query.index('lower(j.referensi)'),query.index('LIMIT'))
        self.assertIn('scoped AS MATERIALIZED',query)
        self.assertEqual(query.count('lajur.status_biaya_berulang58('),1)
        self.assertIn('h.perusahaan_id=j.perusahaan_id',query)
        self.assertIn('(d.perusahaan_id,d.id)=(j.perusahaan_id,',query)
        self.conn.execute.assert_called_once()

    def test_listing_rejects_invalid_input_before_queries(self):
        for kwargs in(dict(q='x'*101),dict(q='x\n'),dict(status='running'),dict(status=[]),dict(page=True),dict(page=0)):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):read.listing(self.conn,**kwargs)
        self.conn.execute.assert_not_called()

    def test_all_paged_readers_use_exact_size_plus_sentinel_and_bound_offset(self):
        self.conn.execute.return_value.fetchall.return_value=[]
        for size in(10,20,50,100):
            token=paging._current.set(paging.Preferences(size=size))
            try:
                for fn,args in((read.listing,()),(read.events,(ROOT,)),(read.versions,(ROOT,))):
                    fn(self.conn,*args,page=3);query,params=self.query()
                    self.assertIn('LIMIT '+str(size+1)+' OFFSET %s',query)
                    self.assertEqual(params[-1],size*2)
            finally:paging._current.reset(token)

    def test_source_latest_or_missing_is_explicitly_scoped(self):
        expected=dict(id=ROOT,versi=2)
        self.conn.execute.return_value.fetchone.return_value=(expected,)
        self.assertEqual(read.source(self.conn,UUID(ROOT)),expected)
        query,args=self.query();self.assertEqual(args,(ROOT,))
        self.assertIn('j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())',query)
        self.assertIn('ORDER BY j.versi DESC LIMIT 1',query)
        self.conn.execute.return_value.fetchone.return_value=None
        self.assertIsNone(read.source(self.conn,ROOT))

    def test_state_counts_unique_ordinals_not_attempts_and_never_invents_backlog(self):
        state=dict(status='tertahan',jadwal=dict(akar_id=ROOT),worker=None)
        counts=dict(berhasil=2,gagal=1,tertunda=None)
        self.conn.execute.return_value.fetchone.return_value=(state,counts)
        self.assertEqual(read.state(self.conn,ROOT),dict(state,counts=counts,labels_basis='master_saat_ini'))
        self.assertNotIn('counts',state)
        query,args=self.query();self.assertEqual(args,(ROOT,))
        self.assertIn('count(DISTINCT e.ordinal)',query)
        self.assertIn("(ok.perusahaan_id,ok.akar_id,ok.ordinal,ok.jenis)=(e.perusahaan_id,e.akar_id,e.ordinal,'berhasil')",query)
        self.assertIn("'tertunda',NULL",query)
        self.assertNotIn('tanggal_biaya_berulang58(',query)
        self.assertNotIn('generate_series',query)
        self.assertEqual(query.count('lajur.status_biaya_berulang58('),1)
        self.conn.execute.return_value.fetchone.return_value=None
        self.assertIsNone(read.state(self.conn,ROOT))

    def test_event_and_version_sources_keep_company_join_keys(self):
        self.conn.execute.return_value.fetchall.return_value=[(dict(ordinal=2),)]
        self.assertEqual(read.events(self.conn,ROOT),[dict(ordinal=2)])
        query,args=self.query()
        self.assertIn('(d.perusahaan_id,d.id)=(e.perusahaan_id,e.dokumen_id)',query)
        self.assertIn('(n.perusahaan_id,n.jurnal_id)=(e.perusahaan_id,e.jurnal_id)',query)
        self.assertIn('e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())',query)
        self.assertIn('ORDER BY e.waktu DESC,e.id',query)
        read.versions(self.conn,ROOT);query,args=self.query()
        self.assertIn('ORDER BY j.versi DESC,j.id',query)
        self.assertIn('j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())',query)

    def test_invalid_roots_never_query_or_parse_into_sql(self):
        for fn in(read.source,read.state,read.events,read.versions):
            with self.subTest(fn=fn.__name__),self.assertRaises(ValueError):fn(self.conn,"';DROP TABLE x")
        self.conn.execute.assert_not_called()

    def test_queries_are_select_only_never_set_role_or_take_row_locks(self):
        self.conn.execute.return_value.fetchall.return_value=[]
        self.conn.execute.return_value.fetchone.return_value=None
        for fn,args in((read.listing,()),(read.source,(ROOT,)),(read.state,(ROOT,)),(read.events,(ROOT,)),(read.versions,(ROOT,))):
            fn(self.conn,*args);query,params=self.query()
            self.assertNotRegex(query.upper(),r'\b(INSERT|UPDATE|DELETE|GRANT|REVOKE|SET ROLE|TRUNCATE)\b')
            self.assertNotIn('FOR SHARE',query);self.assertNotIn('FOR UPDATE',query)
            self.assertEqual(query.count('%s'),len(params))

    def test_values_reverse_roundtrip_decimal_dates_tags_and_compat_without_mutation(self):
        source=dict(id=ROOT,versi=3,mulai=date(2027,1,31),interval_bulan=12,selesai=None,referensi='Sewa',item=[dict(penerima=UUID(PERSON),uraian='Sewa kantor',akun_beban='6101',jumlah=Decimal('10.50'),tag=['kantor'],tempo_hari=30,mode_bayar='terutang',mode_pajak='tanpa_pajak')])
        before=deepcopy(source);values=read.values_from(source)
        self.assertEqual(source,before);self.assertNotIn('id',values);self.assertNotIn('versi',values)
        self.assertEqual(values['items'][0]['jumlah'],'10.50');self.assertEqual(values['items'][0]['tempo_hari'],'30')
        self.assertEqual(values['terapkan_tertunda'],'')
        for key,value in form.COMPAT.items():self.assertEqual(values['items'][0][key],value)
        self.assertEqual(form.normalize(values)['item'][0]['jumlah'],'10.50')
        values['items'][0]['tag'].append('new');self.assertEqual(source,before)
        source['selesai']='2027-12-31';self.assertEqual(read.values_from(source)['tanpa_akhir'],'')

    def test_state_labels_one_bounded_company_scoped_batch_and_preserves_raw(self):
        raw=dict(status='aktif',jadwal=dict(akar_id=ROOT,item=[dict(penerima=PERSON,akun_beban='6101',uraian='Sewa',jumlah='100.50',tag=[],tempo_hari=30)]))
        original=deepcopy(raw)
        self.conn.execute.return_value.fetchone.side_effect=[(raw,dict(berhasil=0,gagal=0,tertunda=None)),({PERSON:dict(nama='Pemasok kini',aktif=True)},{'6101':dict(nama='Sewa kantor',aktif=False)})]
        result=read.state(self.conn,ROOT)
        self.assertEqual(self.conn.execute.call_count,2)
        self.assertEqual(result['labels_basis'],'master_saat_ini')
        item=result['jadwal']['item'][0]
        self.assertEqual(item['nama_penerima'],'Pemasok kini')
        self.assertEqual(item['akun_beban_label'],'6101 · Sewa kantor · nonaktif')
        self.assertFalse(item['akun_beban_aktif']);self.assertEqual(item['akun_beban_label_status'],'nonaktif')
        self.assertEqual(item['penerima'],PERSON);self.assertEqual(raw,original)
        query,args=self.query()
        self.assertIn('k.perusahaan_id=scope.perusahaan_id',query)
        self.assertIn('r.perusahaan_id=scope.perusahaan_id',query)
        self.assertIn('k.id=ANY(%s::uuid[])',query);self.assertIn('r.kode=ANY(%s::text[])',query)
        self.assertEqual(args,([PERSON],['6101']))
        self.assertNotRegex(query.upper(),r'\b(UPDATE|INSERT|GRANT|SET ROLE)\b')

    def test_missing_master_labels_are_explicit_without_name_or_zero_invention(self):
        raw=dict(jadwal=dict(item=[dict(penerima=PERSON,akun_beban='6101')]))
        self.conn.execute.return_value.fetchone.return_value=({}, {})
        out=read._current_labels(self.conn,raw);item=out['jadwal']['item'][0]
        self.assertEqual(item['nama_penerima'],'Penerima tidak tersedia · ID '+PERSON)
        self.assertEqual(item['penerima_label_status'],'tidak_tersedia');self.assertIsNone(item['penerima_aktif'])
        self.assertEqual(item['akun_beban_label'],'6101 · akun tidak tersedia')
        self.assertEqual(item['akun_beban_label_status'],'tidak_tersedia')
        self.assertNotIn('nama_penerima',raw['jadwal']['item'][0])

    def test_inactive_contact_is_visible_and_repeated_ids_do_not_make_n_plus_one(self):
        item=dict(penerima=PERSON,akun_beban='6101')
        raw=dict(jadwal=dict(item=[deepcopy(item)for i in range(40)]))
        self.conn.execute.return_value.fetchone.return_value=({PERSON:dict(nama='Kontak lama',aktif=False)},{'6101':dict(nama='Beban',aktif=True)})
        result=read._current_labels(self.conn,raw)
        self.conn.execute.assert_called_once()
        self.assertEqual(self.query()[1],([PERSON],['6101']))
        self.assertEqual(result['jadwal']['item'][0]['nama_penerima'],'Kontak lama · nonaktif')
        raw['jadwal']['item'].append(item)
        with self.assertRaises(ValueError):read._current_labels(self.conn,raw)
        self.assertEqual(self.conn.execute.call_count,1)

    def test_display_enrichment_does_not_change_reverse_form_values(self):
        row=dict(mulai='2027-01-01',interval_bulan=1,selesai=None,referensi='',item=[dict(penerima=PERSON,akun_beban='6101',uraian='Sewa',jumlah=Decimal('100.50'),tag=['kantor'],tempo_hari=30)])
        self.conn.execute.return_value.fetchone.return_value=({PERSON:dict(nama='Nama terkini',aktif=True)},{'6101':dict(nama='Beban terkini',aktif=True)})
        enriched=read._current_labels(self.conn,dict(jadwal=row))
        self.assertEqual(read.values_from(enriched['jadwal']),read.values_from(row))

    def test_source_version_exact_basis_and_missing_never_fall_back_to_latest(self):
        expected=dict(akar_id=ROOT,versi=7,referensi='Basis lama')
        self.conn.execute.return_value.fetchone.return_value=(expected,)
        self.assertIs(read.source_version(self.conn,UUID(ROOT),7),expected)
        query,args=self.query();self.assertEqual(args,(ROOT,7))
        self.assertIn('j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())',query)
        self.assertIn('(j.akar_id,j.versi)=(%s::uuid,%s::integer)',query)
        self.assertNotIn('ORDER BY',query);self.assertNotIn('DESC',query)
        self.assertNotIn('MAX(',query);self.assertNotIn('LIMIT',query)
        self.conn.execute.assert_called_once();self.conn.reset_mock()
        self.conn.execute.return_value.fetchone.return_value=None
        self.assertIsNone(read.source_version(self.conn,ROOT,1))
        self.conn.execute.assert_called_once()

    def test_source_version_bounds_reject_invalid_before_db(self):
        self.conn.execute.return_value.fetchone.return_value=None
        read.source_version(self.conn,ROOT,2147483646)
        self.assertEqual(self.query()[1],(ROOT,2147483646));self.conn.reset_mock()
        for revision in(0,-1,2147483647,True,False,'1',1.0,None):
            with self.subTest(revision=revision),self.assertRaises(ValueError):
                read.source_version(self.conn,ROOT,revision)
        with self.assertRaises(ValueError):read.source_version(self.conn,'not-uuid',1)
        self.conn.execute.assert_not_called()

    def test_source_version_query_is_readonly_without_locks_or_identity_changes(self):
        self.conn.execute.return_value.fetchone.return_value=None
        read.source_version(self.conn,ROOT,1);query,args=self.query()
        self.assertNotRegex(query.upper(),r'\b(INSERT|UPDATE|DELETE|GRANT|REVOKE|SET ROLE|TRUNCATE)\b')
        self.assertNotIn('FOR SHARE',query);self.assertNotIn('FOR UPDATE',query)
        self.assertEqual(query.count('%s'),len(args))

if __name__=='__main__':unittest.main()
