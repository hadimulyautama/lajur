import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { LotConversionApplication, LotConversionBootstrap } from './App';
import { ApiError, PREFIX, readBootstrap, type Session } from './api';

const company = '00000002-1111-4111-8111-111111111111';
const otherCompany = '00000003-1111-4111-8111-111111111111';
const session: Session = { api_version: '1', actor_id: '00000001-1111-4111-8111-111111111111', company_id: company, company_name: 'QA Bootstrap', csrf_token: 'returned-by-server', today: '2026-12-10', capabilities: { read: true, write: true } };
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const calls: { url: string; init: RequestInit | undefined }[] = [];
function server(handler?: (url: string, init?: RequestInit) => Response | Promise<Response> | undefined) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    const value = handler?.(url, init); if (value !== undefined) return value;
    if (url === PREFIX + '/bootstrap') return json(session);
    if (url.startsWith(PREFIX + '/documents?')) return json({ items: [], pagination: { page: 1, per_page: 20, total: 0, more: false } });
    throw new Error('Unexpected fixture route ' + url);
  }));
}
function setup(element: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false }, mutations: { retry: false } } });
  const router = createMemoryRouter([{ path: '*', element: <QueryClientProvider client={client}>{element}</QueryClientProvider> }], { initialEntries: ['/'] });
  return { ...render(<RouterProvider router={router} />), client, user: userEvent.setup() };
}
beforeEach(() => { calls.length = 0; sessionStorage.clear(); vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Initial shell-company bootstrap (HTTP mock)', () => {
  it('sends the captured company header before having any Session, actor or CSRF credentials', async () => {
    server(); setup(<LotConversionBootstrap companyHint={company} />);
    await screen.findByText('Belum ada konversi yang cocok.');
    const first = calls[0], headers = new Headers(first.init?.headers);
    expect(first.url).toBe(PREFIX + '/bootstrap'); expect(first.init?.method).toBe('GET'); expect(first.init?.credentials).toBe('same-origin'); expect(first.init?.cache).toBe('no-store');
    expect(headers.get('X-Lajur-Company')).toBe(company); expect(headers.get('Accept')).toBe('application/json');
    expect([...headers.keys()].sort()).toEqual(['accept', 'x-lajur-company']); expect(first.init?.body).toBeUndefined();
    expect(calls.every(call => call.init?.method !== 'POST')).toBe(true);
  });
  it.each([undefined, '', 'not-a-company', '00000000-0000-0000-0000-000000000000'])('does not send any request for missing or invalid shell company %j', async companyHint => {
    server(); setup(<LotConversionBootstrap companyHint={companyHint} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Identitas perusahaan pada halaman tidak sah.');
    await act(async () => { await Promise.resolve(); }); expect(calls).toHaveLength(0);
    expect(screen.queryByRole('button', { name: 'Coba lagi' })).not.toBeInTheDocument();
  });
  it('rejects a valid bootstrap from a different company and does not load any catalogue', async () => {
    server(url => url === PREFIX + '/bootstrap' ? json({ ...session, company_id: otherCompany }) : undefined);
    setup(<LotConversionBootstrap companyHint={company} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Perusahaan telah berubah.');
    expect(calls).toHaveLength(1); expect(screen.queryByRole('button', { name: 'Tambah Konversi' })).not.toBeInTheDocument();
  });
  it('aborts and holds a delayed old reply when the shell company changes rather than hydrating it', async () => {
    let finish: ((response: Response) => void) | undefined;
    server(url => url === PREFIX + '/bootstrap' ? new Promise(resolve => { finish = resolve; }) : undefined);
    function Harness() { const [hint, setHint] = useState(company); return <><button onClick={() => setHint(otherCompany)}>Ubah perusahaan shell</button><LotConversionBootstrap companyHint={hint} /></>; }
    const { user } = setup(<Harness />); await waitFor(() => expect(finish).toBeDefined());
    const signal = calls[0].init?.signal;
    await user.click(screen.getByRole('button', { name: 'Ubah perusahaan shell' }));
    await waitFor(() => expect(signal?.aborted).toBe(true));
    await act(async () => finish!(json(session)));
    expect(screen.getByRole('alert')).toHaveTextContent('Perusahaan halaman berubah saat dimuat.'); expect(calls).toHaveLength(1);
    expect(screen.queryByRole('button', { name: 'Tambah Konversi' })).not.toBeInTheDocument();
  });
  it('preserves the existing authenticated HTTP failure semantics and never fabricates an actor', async () => {
    server(() => json({ code: 'conflict', message: 'Sesi perusahaan sudah berpindah.', fields: [{ field: 'company_id', message: 'Muat ulang.' }], request_id: null }, 409));
    const failure = await readBootstrap(company).catch(error => error);
    expect(failure).toBeInstanceOf(ApiError); expect(failure.status).toBe(409); expect(failure.detail.code).toBe('conflict');
    expect(failure.message).toBe('Sesi perusahaan sudah berpindah.'); expect(calls[0].init?.body).toBeUndefined();
  });
  it('keeps the standalone parent-Session application valid with a real company-scoped bootstrap', async () => {
    server(); setup(<LotConversionApplication parent={session} />); await screen.findByText('Belum ada konversi yang cocok.');
    expect(new Headers(calls[0].init?.headers).get('X-Lajur-Company')).toBe(company);
    expect(calls.every(call => call.init?.method !== 'POST')).toBe(true);
  });
  it('guards the initial-read helper itself against invalid hints before touching fetch', async () => {
    server(); await expect(readBootstrap('invalid')).rejects.toMatchObject({ status: 409 }); expect(calls).toHaveLength(0);
  });
});
