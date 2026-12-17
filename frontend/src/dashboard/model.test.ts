import {afterEach,describe,expect,it,vi} from 'vitest';
import {readCash,summarize} from './model';
import {config,company,session,report} from './fixtures';
afterEach(()=>vi.unstubAllGlobals());
const summarizeTest=(r=report())=>summarize(r,company,'2026-12-01','2026-12-17','2026-12-17T02:00:00Z');
describe('read-only dashboard source',()=>{
 it('uses full totals even when only one of 123 detail rows is present',()=>{expect(summarizeTest()).toMatchObject({closing:'17500',opening:'12500',change:'5000'});});
 it('keeps proven zero distinct from unavailable',()=>{const r=report();r.snapshot.cash.closing_minor='0';expect(summarizeTest(r).closing).toBe('0');});
 it.each(['company_id','kind','from','requested_to','cutoff','server_business_day','timezone','page','per_page','q','invalid_journal_count','cash_root_present','snapshot_fingerprint'])('rejects changed snapshot %s',(key)=>{const r=report();(r.snapshot as unknown as Record<string,unknown>)[key]=null;expect(()=>summarizeTest(r)).toThrow();});
 it.each(['balance_difference_minor','cash_difference_minor'])('rejects reconciliation error %s',(key)=>{const r=report();(r as unknown as Record<string,unknown>)[key]='1';expect(()=>summarizeTest(r)).toThrow();});
 it.each(['NaN','1.5','+1','01','-0','1e3','9007199254740993.1'])('rejects unsafe monetary representation %s',(bad)=>{const r=report();r.snapshot.cash.closing_minor=bad;expect(()=>summarizeTest(r)).toThrow();});
 it('preserves integer precision above Number.MAX_SAFE_INTEGER',()=>{const r=report();r.snapshot.cash.opening_minor='900719925474099300';r.snapshot.cash.closing_minor='900719925474099301';expect(summarizeTest(r).change).toBe('1');});
 it('does not treat missing cash root as zero',()=>{const r=report();r.snapshot.cash_root_present=false;expect(()=>summarizeTest(r)).toThrow();});
 it('only calls existing GETs, with no-store and tenant header, without pagination walks',async()=>{const fetcher=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(session))).mockResolvedValueOnce(new Response(JSON.stringify(report())));vi.stubGlobal('fetch',fetcher);await readCash(config,new AbortController().signal);expect(fetcher).toHaveBeenCalledTimes(2);expect(fetcher.mock.calls[0][0]).toBe('/api/v1/accounting/reports/bootstrap');expect(fetcher.mock.calls[1][0]).toContain('/snapshot?kind=cash&from=2026-12-01&to=2026-12-17&q=&page=1&per_page=10');expect(fetcher.mock.calls[1][1]).toMatchObject({method:'GET',credentials:'same-origin',cache:'no-store',headers:{'X-Lajur-Company':company}});});
 it.each([{company_id:'33333333-3333-4333-8333-333333333333'},{actor_id:'44444444-4444-4444-8444-444444444444'},{capabilities:{read:false,write:false}},{today:'2026-02-30'}])('fails closed before report request when bootstrap changes %j',async(delta)=>{const f=vi.fn().mockResolvedValue(new Response(JSON.stringify({...session,...delta})));vi.stubGlobal('fetch',f);await expect(readCash(config,new AbortController().signal)).rejects.toThrow();expect(f).toHaveBeenCalledTimes(1);});
});
