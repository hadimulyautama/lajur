"""Public46 preview/share-lock boundary; synthetic connections, no PostgreSQL."""
from contextlib import ExitStack,contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock,patch
from uuid import uuid4
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman_web as screen,pengiriman_read as reads
from test_pengiriman_tampilan import ACTOR,COMPANY,SHIPMENT,ORDER,order,record,values

ACTIVE=(ACTOR,COMPANY,'session-hash')


class Connection:
    def __init__(self,mode,*,marked=False,fail=False):
        self.mode=mode;self.penjualan_preview=marked;self.fail=fail
        self.queries=[];self.commits=0;self.rollbacks=0;self.closed=0;self.entered=0
    def __enter__(self):self.entered+=1;return self
    def __exit__(self,kind,error,trace):
        if kind:self.rollback()
        else:self.commits+=1
        self.close()
    @contextmanager
    def transaction(self):yield
    def rollback(self):self.rollbacks+=1
    def close(self):self.closed+=1
    def execute(self,query,params=None):
        self.queries.append((query,params))
        if 'pratinjau_pengiriman46' in query:
            if self.mode=='read' or self.fail:raise reads.psycopg.errors.ReadOnlySqlTransaction('cannot execute SELECT FOR SHARE')
            return SimpleNamespace(fetchone=lambda:(dict(snapshot={'calculated':True},fingerprint='a'*64),))
        if 'simpan_pengiriman46'in query:return SimpleNamespace(fetchone=lambda:(SHIPMENT,))
        raise AssertionError('Unexpected query in boundary test: '+query)


class Principal:
    def __init__(self,*,mark_write=False,fail_preview=False):self.calls=[];self.connections=[];self.mark_write=mark_write;self.fail_preview=fail_preview
    def __call__(self,session,*,read_snapshot=False,preview_snapshot=False):
        self.calls.append((session,read_snapshot,preview_snapshot))
        mode='preview'if preview_snapshot else'read'if read_snapshot else'write'
        connection=Connection(mode,marked=preview_snapshot or(mode=='write'and self.mark_write),fail=preview_snapshot and self.fail_preview)
        self.connections.append(connection);return connection


def save_values():
    result=values();result['raw']['serah_terima']='ya';result['fingerprint']='a'*64
    return result


class ShipmentPreviewBoundary(unittest.TestCase):
    def test_preview_uses_same_principal_repeatable_read_write_rollback_close(self):
        principal=Principal();raw=save_values();before=deepcopy(raw)
        with patch.object(screen.gate,'enabled',return_value=True),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen,'available'),patch.object(screen,'tax_source_available'):
            result=screen.preview_values(ACTIVE,SHIPMENT,raw)
        self.assertEqual(principal.calls,[(ACTIVE,False,True)])
        connection=principal.connections[0]
        self.assertEqual(connection.mode,'preview');self.assertEqual(connection.entered,0)
        self.assertEqual((connection.commits,connection.rollbacks,connection.closed),(0,1,1))
        self.assertEqual(result['fingerprint'],'a'*64)
        self.assertEqual(raw,before)
        self.assertEqual(len(connection.queries),1)

    def test_failed_preview_is_rolled_back_and_real_failure_not_hidden(self):
        principal=Principal(fail_preview=True)
        with patch.object(screen.gate,'enabled',return_value=True),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen,'available'),patch.object(screen,'tax_source_available'):
            with self.assertRaises(reads.psycopg.errors.ReadOnlySqlTransaction):screen.preview_values(ACTIVE,SHIPMENT,save_values())
        connection=principal.connections[0]
        self.assertEqual((connection.commits,connection.rollbacks,connection.closed),(0,1,1))

    def test_fresh_save_has_no_prior_eligibility_preview_or_share_lock(self):
        principal=Principal();raw=save_values()
        with patch.object(screen.gate,'enabled',return_value=True),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen,'available'),patch.object(screen,'tax_source_available'),patch.object(reads,'editable')as eligible:
            result=screen.save_values(ACTIVE,SHIPMENT,raw)
        self.assertEqual(result,SHIPMENT)
        self.assertEqual(principal.calls,[(ACTIVE,False,False)])
        connection=principal.connections[0]
        self.assertEqual(connection.mode,'write');self.assertEqual(connection.commits,1)
        self.assertEqual(len(connection.queries),1)
        self.assertIn('simpan_pengiriman46',connection.queries[0][0]);eligible.assert_not_called()

    def test_missing_fingerprint_calculates_separately_then_fresh_save_once(self):
        principal=Principal();raw=save_values();raw['fingerprint']=''
        with patch.object(screen.gate,'enabled',return_value=True),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen,'available'),patch.object(screen,'tax_source_available'),patch.object(reads,'receipt',return_value=None):
            screen.save_values(ACTIVE,SHIPMENT,raw)
        self.assertEqual([connection.mode for connection in principal.connections],['read','preview','write'])
        preview=principal.connections[1];writer=principal.connections[2]
        self.assertIsNot(preview,writer)
        self.assertEqual((preview.commits,preview.rollbacks,preview.closed),(0,1,1))
        self.assertEqual(writer.commits,1)
        self.assertEqual(len(writer.queries),1);self.assertIn('simpan_pengiriman46',writer.queries[0][0])
        self.assertEqual(raw['fingerprint'],'a'*64)

    def test_public46_save_rejects_preview_marker_before_any_query(self):
        principal=Principal(mark_write=True)
        with patch.object(screen.gate,'enabled',return_value=True),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen,'available')as available,patch.object(screen,'tax_source_available')as source:
            with self.assertRaisesRegex(screen.domain.Invalid,'konteks pratinjau'):screen.save_values(ACTIVE,SHIPMENT,save_values())
        connection=principal.connections[0]
        self.assertEqual(connection.queries,[]);self.assertEqual(connection.commits,0)
        available.assert_not_called();source.assert_not_called()

    def test_detail_edit_and_delete_confirmation_use_preview_context_for_eligibility(self):
        for operation in(screen.detail,screen.edit,screen.delete_confirmation):
            principal=Principal();saved=record();saved.update(pesanan_id=ORDER,order_revisi=1)
            source=order();request=SimpleNamespace(cookies={'lajur_csrf':'csrf'})
            with self.subTest(operation=operation.__name__),ExitStack()as stack:
                for target,name,value in[(screen,'session_for',ACTIVE),(screen.gate,'enabled',True),(screen,'available',None),
                        (reads,'source',saved),(reads,'position',{'available':False}),(reads,'invoice_action',saved),
                        (reads,'tax_successor_ready',False),(reads,'history',[]),(reads,'journal_names',None),
                        (screen.orders,'get_record',source),(screen.orders,'names',None),(reads,'decorate_order',source),
                        (reads,'options',{}),(screen.view,'detail','<p>Detail ready</p>'),
                        (screen.view,'editor','<p>Editor ready</p>'),(screen.view,'confirm_delete','<p>Delete ready</p>')]:
                    stack.enter_context(patch.object(target,name,return_value=value))
                stack.enter_context(patch.object(screen.web,'_principal',side_effect=principal))
                stack.enter_context(patch.object(screen.web,'_stream_page',side_effect=lambda title,active,request,load,scaffold,**kw:HTMLResponse(load())))
                response=operation(request,SHIPMENT)
                self.assertEqual(response.status_code,200)
                self.assertEqual(principal.calls,[(ACTIVE,False,True)])
                connection=principal.connections[0]
                self.assertEqual((connection.commits,connection.rollbacks,connection.closed),(0,1,1))
                self.assertEqual(connection.entered,0)
                self.assertEqual(len(connection.queries),1)
                self.assertIn('pratinjau_pengiriman46',connection.queries[0][0])


if __name__=='__main__':unittest.main()
