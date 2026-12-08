"""Route-local wire bounds cover supported Unicode documents, not other forms."""
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from urllib.parse import urlencode
from uuid import uuid4
from starlette.requests import Request
from fastapi import HTTPException
from app import pembelian_aset65_web as route,pembelian_dokumen_form as form,pembelian_dokumen as domain
from app.produk_web import _browser_form


def request(body,content_type='application/x-www-form-urlencoded',chunk=4096):
    parts=[body[i:i+chunk]for i in range(0,len(body),chunk)]or[b'']
    async def receive():
        part=parts.pop(0)
        return {'type':'http.request','body':part,'more_body':bool(parts)}
    return Request({'type':'http','method':'POST','path':'/pembelian-aset/'+str(uuid4())+'/simpan','headers':[(b'content-type',content_type.encode())]},receive)


def full_document():
    values=form.initial(uuid4(),'c'*48,'penawaran');raw=values['raw'];raw.update(pemasok=str(uuid4()),pesan='🌾'*2000,nomor_pemasok='🌾'*160,termin='🌾'*80,referensi='🌾'*160)
    raw['item']=[]
    for _ in range(domain.MAX_ITEMS):
        row=form.blank_item();row.update(harga='1000000')
        for key,limit in [('nama',160),('jenis',80),('merek',80),('model',80),('satuan',40),('spesifikasi',1000),('deskripsi',1000)]:row[key]='🌾'*limit
        raw['item'].append(row)
    pairs=[(key,values[key])for key in form.CONTROL]+[(key,raw[key])for key in form.HEADER]
    pairs.extend(('item.'+str(n)+'.'+key,value)for n,row in enumerate(raw['item'])for key,value in row.items())
    return urlencode(pairs).encode()


class LocalWireBound(unittest.IsolatedAsyncioTestCase):
    async def test_all_40_valid_rows_at_unicode_limits_survive_chunked_form(self):
        raw=full_document();self.assertGreater(len(raw),65536);self.assertLess(len(raw),route.MAX_FORM_BYTES)
        parsed=form.parse(await route.submitted_form(request(raw)))
        normalized=domain.normalize_input(parsed['raw'])
        self.assertEqual(len(normalized['item']),40);self.assertEqual(normalized['item'][-1]['spesifikasi'],'🌾'*1000)
        self.assertEqual(domain.commercial_totals(normalized)['total_minor'],4000000000)
    async def test_decoded_sql_bound_has_clear_error_separate_from_wire_bound(self):
        parsed=form.parse(await route.submitted_form(request(full_document())))
        with self.assertRaises(domain.Invalid)as exc:form.check_storage_size(domain.normalize_input(parsed['raw']))
        self.assertIn('seluruh isian tetap',str(exc.exception))
        for row in parsed['raw']['item']:
            row.update(nama='Peralatan uji',jenis='',merek='',model='',satuan='unit',spesifikasi='規'*900,deskripsi='説'*900)
        parsed['raw'].update(pesan='',nomor_pemasok='',termin='',referensi='')
        form.check_storage_size(domain.normalize_input(parsed['raw']))

    async def test_same_body_does_not_raise_shared_parser_limit(self):
        with self.assertRaises(HTTPException)as exc:await _browser_form(request(full_document()),1200)
        self.assertEqual(exc.exception.status_code,413)
    async def test_local_bound_rejects_chunked_overflow(self):
        with self.assertRaises(HTTPException)as exc:await route.submitted_form(request(b'x'*(route.MAX_FORM_BYTES+1),chunk=65536))
        self.assertEqual(exc.exception.status_code,413)
    async def test_fields_are_still_bounded(self):
        with self.assertRaises(HTTPException)as exc:await route.submitted_form(request(urlencode([('x'+str(n),'1')for n in range(1201)]).encode()))
        self.assertEqual(exc.exception.status_code,422)
    async def test_content_type_and_encoding_remain_strict(self):
        for body,content,status in [(b'x=1','multipart/form-data',415),(b'x=%ff','application/x-www-form-urlencoded',422),(b'x=\xff','application/x-www-form-urlencoded',422)]:
            with self.subTest(status=status,body=body),self.assertRaises(HTTPException)as exc:await route.submitted_form(request(body,content))
            self.assertEqual(exc.exception.status_code,status)

if __name__=='__main__':unittest.main()
