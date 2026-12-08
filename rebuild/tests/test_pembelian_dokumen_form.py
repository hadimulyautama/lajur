import copy
import unittest
from uuid import uuid4
from starlette.datastructures import FormData
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_dokumen_form as f
from app import pembelian_dokumen as d


def pairs(v):
    return list((k,v[k])for k in f.CONTROL)+[(k,v['raw'][k])for k in f.HEADER]+[(f'item.{i}.{k}',value)for i,row in enumerate(v['raw']['item'])for k,value in row.items()]


class DocumentForm(unittest.TestCase):
    def test_row_controls_never_change_request_or_original_input(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0]['nama']='Nama yang sudah diketik';v['aksi']='tambah_baris'
        before=copy.deepcopy(v);added=f.edit_rows(f.parse(FormData(pairs(v))),record=None)
        self.assertEqual(v,before);self.assertEqual(added['permintaan'],v['permintaan'])
        self.assertEqual(added['event'],v['event']);self.assertEqual(added['raw']['item'][0]['nama'],'Nama yang sudah diketik')
        self.assertEqual(len(added['raw']['item']),2)
        self.assertNotEqual(added['raw']['item'][0]['id'],added['raw']['item'][1]['id'])
        added['aksi']='hapus_baris.1';removed=f.edit_rows(added,record=None)
        self.assertEqual(len(removed['raw']['item']),1);self.assertEqual(removed['raw']['item'][0],before['raw']['item'][0])

    def test_duplicate_omitted_or_sparse_fields_do_not_shift_rows(self):
        v=f.initial(uuid4(),'csrf');p=pairs(v)
        for bad in(p+[('company',v['company'])],[(k,x)for k,x in p if k!='item.0.harga'],[(k.replace('item.0.','item.1.'),x)for k,x in p]):
            with self.subTest(bad=bad[-1][0]),self.assertRaises(d.Invalid):f.parse(FormData(bad))

    def test_source_record_blocks_row_changes_after_parse(self):
        v=f.initial(uuid4(),'csrf');v['aksi']='tambah_baris'
        parsed=f.parse(FormData(pairs(v)))
        record=dict(snapshot=dict(asal_penawaran=dict(versi=str(uuid4()))))
        before=copy.deepcopy(parsed)
        with self.assertRaises(d.Invalid):f.edit_rows(parsed,record=record)
        self.assertEqual(parsed,before)

    def test_does_not_accept_an_asset_field_as_goods(self):
        v=f.initial(uuid4(),'csrf');p=pairs(v)+[('item.0.aset',str(uuid4()))]
        with self.assertRaises(d.Invalid):f.parse(FormData(p))

    def test_keep_one_line_and_bound_total_form(self):
        v=f.initial(uuid4(),'csrf');v['aksi']='hapus_baris.0'
        with self.assertRaises(d.Invalid):f.edit_rows(v,record=None)
        v=f.initial(uuid4(),'csrf');v['raw']['item']=[f.blank_item()for _ in range(40)]
        self.assertEqual(len(f.parse(FormData(pairs(v)))['raw']['item']),40)
        v['aksi']='tambah_baris'
        with self.assertRaises(d.Invalid):f.edit_rows(v,record=None)

if __name__=='__main__':unittest.main()
