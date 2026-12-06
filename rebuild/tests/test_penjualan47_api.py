"""Private facade contract tests: mocks/source only, no ACL or database calls."""
from datetime import date,datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID
import re,sys,unittest
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penjualan47_api as api

ID=UUID('10000000-0000-0000-0000-000000000001');FP='a'*64


def example(operation):
    _,fields,defaults=api.OPERATIONS[operation];result={}
    for field,tag in fields:
        if field in defaults:continue
        result[field]={'uuid':ID,'uuids':[ID],'int':0,'positive_int':1,'page':1,'size':20,'limit':40,'raw':{},'reason':'Salah catat','action':'buat','kind':'penerimaan','refund_kind':'retur','fp':FP,'query':'','status':'','date':date(2026,12,6)}[tag]
    return result


def connection(kind,data):
    conn=Mock(penjualan_preview=False);conn.execute.return_value.fetchone.return_value=(dict(kind=kind,data=data),);return conn


class Boundary(unittest.TestCase):
    def test_unknown_or_helper_operation_never_reaches_database(self):
        for operation in('SELECT 1','_snapshot_tagihan48','_dp_tagihan48','registri_penjualan55','kontrak_penjualan56','simpan_tagihan47; DROP SCHEMA lajur',None):
            with self.subTest(operation=operation):
                conn=Mock()
                with self.assertRaises(api.Invalid):api.request(conn,operation,{})
                conn.execute.assert_not_called()

    def test_all26_operations_reject_actor_tenant_role_and_extra_outer_keys(self):
        self.assertEqual(len(api.OPERATIONS),26)
        self.assertEqual(sum(spec[0]in('preview','event')for spec in api.OPERATIONS.values()),18)
        for operation in api.OPERATIONS:
            for field in('perusahaan_id','pengguna_id','prinsipal','role','sql'):
                with self.subTest(operation=operation,field=field):
                    values=example(operation);values[field]='injected';conn=Mock()
                    with self.assertRaises(api.Invalid):api.request(conn,operation,values)
                    conn.execute.assert_not_called()

    def test_required_keys_missing_are_rejected(self):
        for operation,(_,fields,defaults)in api.OPERATIONS.items():
            for field,_ in fields:
                if field in defaults:continue
                values=example(operation);values.pop(field);conn=Mock()
                with self.subTest(operation=operation,field=field),self.assertRaises(api.Invalid):api.request(conn,operation,values)
                conn.execute.assert_not_called()

    def test_one_parameterized_business_call_no_commit_role_or_fallback(self):
        conn=connection('event',str(ID));result=api.request(conn,'simpan_tagihan47',example('simpan_tagihan47'))
        self.assertEqual(result,ID);conn.execute.assert_called_once()
        statement,args=conn.execute.call_args.args
        self.assertEqual(statement,'SELECT lajur.permintaan_penjualan56(%s,%s)')
        self.assertEqual(args[0],'simpan_tagihan47');self.assertEqual(args[1].obj['akar'],str(ID))
        conn.commit.assert_not_called();conn.rollback.assert_not_called();conn.transaction.assert_not_called()

    def test_preview_connection_rejects_every_event_before_execute(self):
        for operation,spec in api.OPERATIONS.items():
            if spec[0]!='event':continue
            conn=Mock(penjualan_preview=True)
            with self.subTest(operation=operation),self.assertRaises(api.Invalid):api.request(conn,operation,example(operation))
            conn.execute.assert_not_called()
        conn=connection('preview',dict(snapshot={},fingerprint=FP));conn.penjualan_preview=True
        api.request(conn,'pratinjau_tagihan47',example('pratinjau_tagihan47'));conn.execute.assert_called_once()
        conn=connection('object',{});conn.penjualan_preview=True
        api.request(conn,'posisi_tagihan47',dict(akar=ID));conn.execute.assert_called_once()

    def test_permission_denial_propagates_without_retry_or_identity_fallback(self):
        conn=Mock();conn.execute.side_effect=psycopg.errors.InsufficientPrivilege('private facade not granted')
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):api.request(conn,'posisi_tagihan47',dict(akar=ID))
        conn.execute.assert_called_once();conn.commit.assert_not_called()

    def test_uuid_and_date_conversion_explicit_defaults_null_only_where_allowed(self):
        values=api.payload('posisi_tagihan47',dict(akar=ID,cutoff=date(2026,12,6)))
        self.assertEqual(values,dict(akar=str(ID),cutoff='2026-12-06',versi=None))
        for cutoff in(datetime(2026,12,6),'2026-02-30',object()):
            with self.subTest(cutoff=cutoff),self.assertRaises(api.Invalid):api.payload('posisi_tagihan47',dict(akar=ID,cutoff=cutoff))
        for page in(None,True,1.0,'1',0,100001):
            with self.subTest(page=page),self.assertRaises(api.Invalid):api.payload('daftar_dana_pesanan53',dict(order=ID,page=page))

    def test_picker_and_operational_page_limits(self):
        self.assertEqual(api.payload('daftar_dana_pesanan53',dict(order=ID))['limit'],40)
        for size in(10,20,50,100):self.assertEqual(api.payload('daftar_tagihan47',dict(page=1,size=size))['size'],size)
        with self.assertRaises(api.Invalid):api.payload('daftar_tagihan47',dict(page=1,size=40))
        with self.assertRaises(api.Invalid):api.payload('daftar_dana_pesanan53',dict(order=ID,limit=41))

    def test_source_ids_bounded_and_uuid_duplicates_canonicalized(self):
        for ids in([], [ID,str(ID)], [UUID(int=i+1)for i in range(41)]):
            with self.subTest(ids_count=len(ids)),self.assertRaises(api.Invalid):api.payload('rincian_sumber_tagihan53',dict(ids=ids))
        self.assertEqual(api.payload('rincian_sumber_tagihan53',dict(ids=[ID]))['ids'],[str(ID)])

    def test_arbitrary_objects_and_money_are_not_default_stringified(self):
        for value in(Decimal('1.00'),date(2026,12,6),object(),float('nan'),1.2):
            values=example('pratinjau_tagihan47');values['raw']={'amount':value}
            with self.subTest(type=type(value)),self.assertRaises(api.Invalid):api.payload('pratinjau_tagihan47',values)
        values=example('pratinjau_tagihan47');values['raw']={'description':'x'*api.MAX_PAYLOAD}
        with self.assertRaises(api.Invalid):api.payload('pratinjau_tagihan47',values)

    def test_envelope_wrong_kind_extra_keys_and_bad_event_never_claim_success(self):
        for envelope in(None,{},dict(kind='object',data=str(ID)),dict(kind='event',data=ID),dict(kind='event',data='bad'),dict(kind='event',data=str(ID),extra=True)):
            conn=Mock(penjualan_preview=False);conn.execute.return_value.fetchone.return_value=(envelope,)
            with self.subTest(envelope=envelope),self.assertRaises(ValueError):api.request(conn,'simpan_tagihan47',example('simpan_tagihan47'))
            conn.commit.assert_not_called()

    def test_preview_exact_shape_and_fingerprint(self):
        good=dict(snapshot={'item':[]},fingerprint=FP)
        self.assertEqual(api.request(connection('preview',good),'pratinjau_tagihan47',example('pratinjau_tagihan47')),good)
        for value in(dict(snapshot={},fingerprint='bad'),dict(snapshot=[],fingerprint=FP),dict(snapshot={},fingerprint=FP,actor='x')):
            with self.subTest(value=value),self.assertRaises(ValueError):api.request(connection('preview',value),'pratinjau_tagihan47',example('pratinjau_tagihan47'))

    def test_rows_cannot_exceed_requested_server_window(self):
        args=dict(page=2,size=10)
        self.assertEqual(len(api.request(connection('rows',[{}]*11),'daftar_tagihan47',args)),11)
        for value in([{}]*12,[1],{},None):
            with self.subTest(value_type=type(value)),self.assertRaises(ValueError):api.request(connection('rows',value),'daftar_tagihan47',args)
        with self.assertRaises(ValueError):api.request(connection('rows',[{}]*41),'sumber_retur_tagihan53',dict(tagihan=ID))
        self.assertEqual(len(api.request(connection('rows',[{}]*41),'daftar_dana_pesanan53',dict(order=ID))),41)

    def test_metadata_hash_only_zeroarg_separate_path_and_complete_own_marker(self):
        data={key:FP for key in api.MODULES};conn=connection('metadata',data)
        self.assertEqual(api.metadata(conn),data);conn.execute.assert_called_once_with('SELECT lajur.kontrak_penjualan56()')
        for changed in({key:value for key,value in data.items()if key!='0056_penjualan_entrypoint'},dict(data,financial_data='x'),dict(data,**{'0056_penjualan_entrypoint':'0'*64})):
            with self.subTest(keys=len(changed)),self.assertRaises(ValueError):api.metadata(connection('metadata',changed))
        with self.assertRaises(ValueError):api.metadata(connection('metadata',None))
        denied=Mock();denied.execute.side_effect=psycopg.errors.InsufficientPrivilege('not granted')
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):api.metadata(denied)
        denied.execute.assert_called_once_with('SELECT lajur.kontrak_penjualan56()')


class PrivateSQLSource(unittest.TestCase):
    def setUp(self):
        self.sql=Path(__file__).resolve().parents[1].joinpath('migrations/0056_penjualan_entrypoint.sql').read_text()
        self.active='\n'.join(line for line in self.sql.splitlines()if not line.lstrip().startswith('--'))
    def test_exact26_literal_dispatches_and_private_revoke_no_privilege_activation(self):
        names=re.findall(r" WHEN '([a-z0-9_]+)' THEN",self.sql)
        self.assertEqual(set(names),set(api.OPERATIONS));self.assertEqual(len(names),52)
        self.assertEqual(len(re.findall(r'^CREATE FUNCTION ',self.active,re.M)),2)
        self.assertEqual(len(re.findall(r'^REVOKE ALL ON FUNCTION ',self.active,re.M)),2)
        self.assertNotRegex(self.active,r'(?im)^\s*(GRANT|ALTER|SET ROLE|SET SESSION AUTHORIZATION|INSERT|UPDATE|DELETE|CREATE TEMP|COMMIT|BEGIN;)\b')
        self.assertNotRegex(self.active,r'(?i)\bEXECUTE\b')
        for principal in('PUBLIC','lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b','lajur_automation_executor'):
            self.assertEqual(self.active.count('FROM '+principal)if principal=='PUBLIC'else self.active.count(','+principal),2)
    def test_auth_precedes_all_calls_and_metadata_contains_no_business_reads(self):
        context=self.active.index('FROM lajur._konteks_pemesanan44()')
        first_call=self.active.index('result:=lajur.pratinjau_tagihan47(')
        self.assertLess(context,first_call)
        body=self.active[self.active.index('CREATE FUNCTION lajur.kontrak_penjualan56()'):]
        self.assertIn('STABLE SECURITY DEFINER SET search_path=pg_catalog',body)
        self.assertNotRegex(body,r'lajur\.(?:_konteks|posisi_|daftar_|simpan_|pratinjau_|penerimaan|tagihan|rekening)')
        self.assertIn("WHERE versi='0056_penjualan_entrypoint'",body);self.assertIn('THEN RETURN NULL',body)
    def test_dispatch_arg_names_and_order_match_existing_private_function_signatures(self):
        migrations=Path(__file__).resolve().parents[1]/'migrations'
        source='\n'.join((migrations/name).read_text()for name in('0048_tagihan_barang.sql','0049_penyelesaian_penjualan.sql','0050_koreksi_retur_penjualan.sql','0053_penjualan_baca.sql'))
        for name,(_,args,_)in api.OPERATIONS.items():
            signature=re.search(r'CREATE(?: OR REPLACE)? FUNCTION lajur\.'+name+r'\(([^\n]*?)\)\s*RETURNS',source).group(1)
            names=[re.match(r'p_(\w+)',part.strip()).group(1)for part in signature.split(',')]
            with self.subTest(name=name):self.assertEqual(names,[field for field,_ in args])

if __name__=='__main__':unittest.main()
