"""Audit 13: one canonical book, and the schedule that actually applies."""
import unittest
from contextlib import nullcontext
from datetime import date
from unittest.mock import patch
from uuid import UUID
import psycopg
from app import aset_projection110 as projection,aset_register as register,aset_susut_posting as posting,aset_susut_web as web,aset_ui_web as ui

ASSET=UUID(int=4);AUTO=dict(status='belum_aktif',label='Belum diaktifkan',keterangan='',tanggal_berikutnya=None,jadwal_id=None,worker=None)
def part(name,**x):return dict(dict(name=name,cost=3000,accumulated=0,months=48,posted_months=0,start=None,stop=None,next=None),**x)
PARTS=[part('Mesin'),part('Panel <b>',cost=1200,start=date(2026,12,21),stop=date(2026,12,23),next=date(2027,1,20)),part('Rangka',start=date(2026,12,21),next=date(2027,1,20))]
def book(**x):return dict(dict(id=ASSET,mode='dengan',acquisition_id=UUID(int=9),adjustment_revision=4,book_verified=True,recognized_amount=4200,depreciated_amount=0,book_value=4200,components=PARTS),**x)

class Connection:
    def __init__(self,rows=()):self.rows=rows
    def transaction(self):return nullcontext()
    def execute(self,*a):return iter(self.rows)

class Audit13(unittest.TestCase):
    def state(self,held=None,clean=True):return dict(clean=clean,held=held,nilai_buku_aktual=3600,journals=[],actual=dict(total=0),state=dict(mode='dengan',plan=None))
    def combined(self,value,**x):
        with patch.object(posting,'reconciliation',return_value=self.state(**x)),patch.object(projection,'canonical',return_value=value):return posting.book_state(None,ASSET)
    def test_the_current_value_is_the_canonical_one_or_none(self):
        self.assertEqual(self.combined(book())['nilai_buku_aktual'],4200)
        pending=self.combined(book(book_verified=False,book_value=None,pending_adjustment_source_count=1))
        self.assertIsNone(pending['nilai_buku_aktual']);self.assertIn('belum direkonsiliasi',pending['held'])
        self.assertIsNone(self.combined(book(),clean=False)['nilai_buku_aktual'])
        self.assertEqual(self.combined(None)['nilai_buku_aktual'],3600)
    def test_the_reader_passes_the_mode_and_hides_an_unproven_book(self):
        seen=[]
        def summaries(c,items):seen.append(items[0]['mode']);items[0].update(book_verified=True,book_value=1,adjustment_revision=0)
        with patch.object(projection,'present',return_value=True),patch.object(register,'get',return_value=dict(id=ASSET,mode='dengan')),patch.object(register,'_book_summaries',summaries):
            self.assertEqual(projection.canonical(Connection(),ASSET)['book_value'],1)
        self.assertEqual(seen,['dengan'])
        for error in(psycopg.errors.TooManyRows,projection.ProjectionUnavailable):
            with patch.object(projection,'present',return_value=True),patch.object(register,'get',return_value=dict(id=ASSET,mode='dengan')),patch.object(register,'_book_summaries',side_effect=error('x')):
                value=projection.canonical(Connection(),ASSET)
            self.assertTrue(value['unreadable']);self.assertIsNone(value['book_value']);self.assertIsNone(value['adjustment_revision'])
        with patch.object(projection,'present',return_value=True),patch.object(register,'get',return_value=dict(id=ASSET,mode='dengan')),patch.object(register,'_book_summaries',side_effect=psycopg.errors.InsufficientPrivilege('x')):
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):projection.canonical(Connection(),ASSET)
    def test_each_kind_of_schedule_is_named(self):
        none=ui.schedule_panel(AUTO,book(mode='tanpa',adjustment_revision=0,components=[]),'tanpa')
        self.assertIn('Tidak berlaku — Tanpa Penyusutan',none);self.assertNotIn('Belum diaktifkan',none)
        parts=ui.schedule_panel(AUTO,book(),'dengan')
        self.assertIn('Jadwal per komponen',parts);self.assertNotIn('Belum diaktifkan',parts);self.assertIn('Panel &lt;b&gt;',parts)
        self.assertIn('Dihentikan 23-12-2026',parts);self.assertIn('Belum dimulai',parts);self.assertEqual(parts.count('20-01-2027'),1)
        self.assertIn('Belum diaktifkan',ui.schedule_panel(AUTO,book(adjustment_revision=0,components=[]),'dengan'))
    def test_asset_level_activation_is_held_where_it_does_not_apply(self):
        state=dict(plan=None,mode='dengan',siap=date(2026,12,1),sources=[1],profile=dict(akun_beban='1',akun_akumulasi='2'),automation=dict(available=True,status='belum_aktif'))
        self.assertEqual(web.formal_activation_hold(dict(state,book=book(adjustment_revision=0))),'')
        self.assertIn('per komponen',web.formal_activation_hold(dict(state,book=book())))
        self.assertIn('belum terverifikasi',web.formal_activation_hold(dict(state,book=book(adjustment_revision=None,unreadable=True))))
        self.assertIn('tidak berlaku',web.formal_activation_hold(dict(state,mode='tanpa')))
