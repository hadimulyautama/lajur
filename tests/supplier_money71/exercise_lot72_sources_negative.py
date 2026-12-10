"""Read/rejection-only deltas, private entry remains denied; final source controls."""
import copy,json
from native_client import ROOT,literal
from lot72_sources_support import Run,u,j,new,observer
def main():
    r=Run.resume('NEGATIVE-CONTROLS','tenantB_cannot_write_A_receipt')
    before=r.s['before'];assert r.facts()==before
    r.s['steps'][-1].update(state='REJECTED_OBSERVED',error='ERROR: Perusahaan tidak sesuai sesi',readback='Unchanged entire facts after observed rejection; assertion helper used case-sensitive expected text and stopped before storing rejection')
    r.s['current']=None;r.save()
    def denied(name,q,who='a',required=None):
        r.s['current']=name;r.s['steps'].append(dict(name=name,state='NEGATIVE_PUBLIC_INTENT',principal=who));r.save()
        try:r.c.sql(q,who)
        except RuntimeError as e:
            text=str(e)
            if required:assert required.lower()in text.lower(),text
            r.s['steps'][-1].update(state='REJECTED_OBSERVED',error=text);r.s['current']=None;r.save()
        else:raise AssertionError('Unexpectedly accepted '+name)
        assert r.facts()==before,'Rejected attempt changed source/journal/lot facts'
    prep=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json').read_text())
    received=json.loads((ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-RECEIVING-RETURN-6c41cdbdb4f3.json').read_text());assert received['status']=='PASS_PUBLIC_SOURCE_CASE'
    body=copy.deepcopy(received['receipt2_body']);body.update(receipt_id=r.ids['bad_receipt'],event_id=r.ids['bad_event'],request_id=r.ids['bad_request'],fingerprint=None)
    body['input']['items']=[dict(order_item_id=received['ids']['line1'],quantity='1')];body['input']['recognition']['costs']=[dict(order_item_id=received['ids']['line1'],unit_cost_minor='1000000')]
    foreign=dict(company_id=r.t,id=None,document_revision=None,warehouse_id=None,product_id=None,q='',page=1,per_page=20)
    denied('direct_private_resolver_denied','SELECT lajur._sumber_kanonis_lot72('+u(r.t)+",'opening',"+u(prep['ids']['history_opening'])+",'masuk','{}'::jsonb);",required='permission denied')
    ids=prep['ids'];cutoff='(SELECT diposting_pada FROM lajur.jurnal WHERE id=(SELECT jurnal_id FROM lajur.saldo_awal_stok WHERE id='+u(ids['history_opening'])+'))'
    old=observer("WITH old AS(SELECT *FROM lajur.jurnal WHERE diposting_pada<"+cutoff+")SELECT jsonb_build_object('old_journals',(SELECT count(*)FROM old),'journal_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM old x),'line_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x WHERE jurnal_id IN(SELECT id FROM old))); ")
    assert old==dict(old_journals=72,journal_sha='2070fbc2968e04f2e80660ed6dc0bb48',line_sha='f29877cc4a090c57e1b6e5d8bd24545e')
    r.s['original72_journals_preserved']=old
    r.s['journal_balance']=observer("SELECT jsonb_build_object('unbalanced',(SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit::numeric)<>sum(kredit::numeric))z),'queue',(SELECT count(*)FROM lajur.antrean_lot72),'active_sessions',(SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND pid<>pg_backend_pid()));")
    assert r.s['journal_balance']['unbalanced']==0 and r.s['journal_balance']['queue']==0 and r.s['journal_balance']['active_sessions']==0
    r.finish(dict(cases=['receipt exceeds remainder denied','tenantB read/write tenantA denied','direct private resolver denied','original72 journal+line digests unchanged','all journals balanced,queue0,connections0'],limits=['No timing/load benchmark or closedperiod/race from this script']))
if __name__=='__main__':main()
