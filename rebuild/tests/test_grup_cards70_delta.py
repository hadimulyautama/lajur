"""Source-B only: contact group cards preserve each original management form."""
import sys,unittest
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import Mock,patch
from uuid import UUID,uuid4
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from app import kontak_web as page,list_paging as paging
import test_master_cards70 as helpers
import test_biaya_berulang58_tampilan as tree
ID=UUID('70000000-0000-0000-0000-000000000001')
class GroupCards(unittest.TestCase):
 def render(self,rows,*,loading=False):
  session=(uuid4(),uuid4(),'hash');request=Mock();request.cookies={'lajur_csrf':'synthetic-token'}
  conn=Mock();conn.execute.return_value.fetchall.return_value=rows
  @contextmanager
  def principal(*args,**kwargs):yield conn
  def stream(title,active,req,load,scaffold):return scaffold if loading else load()
  with patch.object(page,'_session',return_value=session),patch.object(page.web,'_principal',side_effect=principal),patch.object(page.web,'_stream_page',side_effect=stream):html=page.daftar_grup(request)
  return html,conn
 def test_one_nonfinancial_card_and_one_original_rename_form(self):
  html,conn=self.render([(ID,'Grup <panjang>',3)]);dom=helpers.Markup(html)
  cards=dom.cards();self.assertEqual(len(cards),1);self.assertNotIn('href',cards[0]);self.assertIn('Grup <panjang>',dom.text);self.assertNotIn('<panjang>',html);self.assertIn('3 kontak',dom.text)
  self.assertFalse(any('transaction-date'in a.get('class','')or'transaction-amount'in a.get('class','')for t,a in dom.tags))
  self.assertEqual(dom.nested_controls,[])
  actions=[a for t,a in dom.tags if t=='form'and a.get('action')=='/kontak/grup/'+str(ID)]
  self.assertEqual(len(actions),1);self.assertEqual(actions[0]['method'],'post')
  self.assertEqual(sum(t=='button'and a.get('name')=='aksi'and a.get('value')=='ubah'for t,a in dom.tags),1)
  self.assertEqual(sum(t=='td'and a.get('data-mobile-actions')=='1'for t,a in dom.tags),1)
  self.assertTrue(any(a.get('data-row-key')=='grup:'+str(ID)for t,a in dom.tags))
 def test_empty_group_keeps_original_delete_and_rename_once(self):
  html,_=self.render([(ID,'Grup kosong',0)]);dom=helpers.Markup(html)
  self.assertEqual(len([a for t,a in dom.tags if t=='form'and a.get('action')=='/kontak/grup/'+str(ID)]),2)
  self.assertEqual(sum(t=='button'and a.get('value')=='hapus'for t,a in dom.tags),1)
  self.assertEqual(sum(t=='button'and a.get('value')=='ubah'for t,a in dom.tags),1)
  self.assertEqual(dom.nested_controls,[]);self.assertIn('0 kontak',dom.text)
  self.assertEqual(sum(t=='input'and a.get('name')=='nama'and a.get('value')=='Grup kosong'for t,a in dom.tags),1)
 def test_loading_distinct_empty_and_no_query_for_scaffold(self):
  loading,conn=self.render([],loading=True);conn.execute.assert_not_called()
  empty,conn=self.render([]);self.assertIn('Memuat grup kontak',helpers.Markup(loading).text);self.assertNotIn('Memuat grup kontak',helpers.Markup(empty).text);self.assertIn('Tidak ada grup pada halaman ini',helpers.Markup(empty).text)
  self.assertEqual(sum(t=='table'and'data-list-primary'in a for t,a in helpers.Markup(empty).tags),1)
 def test_page_window_and_query_keep_server_contract(self):
  token=paging._current.set(paging.Preferences(10,'/kontak/grup',(('page','1'),('per_page','10'))))
  try:
   rows=[(UUID(int=i+100),'Grup '+str(i),i)for i in range(11)]
   html,conn=self.render(rows);dom=helpers.Markup(html)
   self.assertEqual(len(dom.cards()),10);self.assertNotIn('Grup 10',dom.text)
   self.assertEqual(len({a['data-row-key']for t,a in dom.tags if'data-transaction-row'in a}),10)
   sql,args=conn.execute.call_args.args;self.assertIn('GROUP BY g.id,g.perusahaan_id,g.nama ORDER BY lower(g.nama),g.id LIMIT %s OFFSET %s',sql);self.assertEqual(args,(11,0))
   self.assertTrue(any(t=='a'and'page=2'in a.get('href','')for t,a in dom.tags))
  finally:paging._current.reset(token)
 def test_pager_binds_single_body_before_scoped_script(self):
  token=paging._current.set(paging.Preferences(10,'/kontak/grup',(('page','1'),('per_page','10'))))
  try:html,_=self.render([(UUID(int=i+1),'Grup '+str(i),i)for i in range(11)])
  finally:paging._current.reset(token)
  parsed=tree.Structure(html);footer=next(n for n in parsed.nodes if'data-list-paging'in n.attrs);sibling=footer.previous()
  self.assertEqual(sibling.tag,'div');self.assertIn('table-wrap',sibling.attrs.get('class',''));self.assertEqual(len(sibling.descendants('tbody')),1)
  table=sibling.descendants('table')[0];self.assertIn('data-list-primary',table.attrs)
if __name__=='__main__':unittest.main()
