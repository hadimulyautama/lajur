import type {components} from '../api/canonical-reports.generated';
import {request, type Session} from '../receiving/api';

export type Config = {company: string; actor: string; cashAvailable: boolean; links: Partial<Record<'cash'|'sales'|'purchases'|'receivables'|'payables'|'drafts',string>>};
export type CashSummary = {opening: string; closing: string; change: string; from: string; cutoff: string; readAt: string};
type Report = components['schemas']['Report'];
const prefix = '/api/v1/accounting/reports';
const integer = (v: unknown): v is string => typeof v === 'string' && /^(0|-?[1-9][0-9]*)$/.test(v);
const day = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v+'T00:00:00Z')) && new Date(v+'T00:00:00Z').toISOString().slice(0,10) === v;

export async function readCash(config: Config, signal: AbortSignal): Promise<CashSummary> {
 const session = await request<Session>('/bootstrap', null, signal, undefined, false, prefix);
 if (signal.aborted) throw new Error('Permintaan dibatalkan.');
 if (session.company_id !== config.company || session.actor_id !== config.actor || session.capabilities?.read !== true || !day(session.today)) throw new Error('Sesi atau perusahaan berubah. Buka kembali Beranda.');
 const from = session.today.slice(0,7)+'-01';
 const params = new URLSearchParams({kind:'cash',from,to:session.today,q:'',page:'1',per_page:'10'});
 const report = await request<Report>('/snapshot?'+params,session,signal,undefined,false,prefix);
 if (signal.aborted) throw new Error('Permintaan dibatalkan.');
 return summarize(report,config.company,from,session.today,new Date().toISOString());
}

export function summarize(report: Report, company: string, from: string, to: string, readAt: string): CashSummary {
 const s = report?.snapshot, c = s?.cash;
 if (!s || s.company_id !== company || s.kind !== 'cash' || s.from !== from || s.requested_to !== to || s.cutoff !== to || s.server_business_day !== to || s.timezone !== 'Asia/Jakarta' || s.page !== 1 || s.per_page !== 10 || s.q !== '' || s.invalid_journal_count !== 0 || s.cash_root_present !== true || !/^[a-f0-9]{64}$/.test(s.snapshot_fingerprint) || report.balance_difference_minor !== '0' || report.cash_difference_minor !== '0' || !integer(c?.opening_minor) || !integer(c?.closing_minor) || !day(from) || !day(to) || Number.isNaN(Date.parse(readAt))) {
  throw new Error('Saldo belum dapat diverifikasi. Buka kembali atau coba muat ulang.');
 }
 // Totals belong to the entire canonical snapshot, never to its paginated rows.
 return {opening:c.opening_minor,closing:c.closing_minor,change:(BigInt(c.closing_minor)-BigInt(c.opening_minor)).toString(),from,cutoff:s.cutoff,readAt};
}
