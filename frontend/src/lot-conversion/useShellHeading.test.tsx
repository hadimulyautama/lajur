import { afterEach, expect, it } from 'vitest';
import { cleanup, renderHook } from '@testing-library/react';
import { hasShellHeading, useShellHeading } from './useShellHeading';

const id = '11111111-1111-4111-8111-111111111111', base = '/manufaktur/konversi';
const mount = () => { document.body.innerHTML = '<main id="main-content"><div class="page-location"><nav><ol id="page-breadcrumb"><li>Server</li></ol></nav><a id="page-back" href="/manufaktur" hidden>Kembali</a></div></main>'; };
const back = () => document.querySelector<HTMLAnchorElement>('#page-back')!;
const trail = () => [...document.querySelectorAll('#page-breadcrumb li')].map(li => li.textContent);
afterEach(() => { cleanup(); document.body.replaceChildren(); });

it('hides Back on the tab and shows it on every page below, following client routes', () => {
  mount();
  const view = renderHook(({ path, list }) => useShellHeading(path, list), { initialProps: { path: '/', list: '/' } });
  expect(back().hidden).toBe(true); expect(trail()).toEqual(['Manufaktur', 'Konversi Produk']);
  view.rerender({ path: '/baru', list: '/?q=beras&page=2' });
  expect(back().hidden).toBe(false); expect(back().getAttribute('href')).toBe(base + '?q=beras&page=2');
  expect(trail()).toEqual(['Manufaktur', 'Konversi Produk', 'Tambah']);
  view.rerender({ path: '/dokumen/' + id, list: '/' });
  expect(back().getAttribute('href')).toBe(base); expect(trail().at(-1)).toBe('Detail');
  view.rerender({ path: '/dokumen/' + id + '/ubah', list: '/' });
  expect(back().getAttribute('href')).toBe(base + '/dokumen/' + id); expect(trail()).toEqual(['Manufaktur', 'Konversi Produk', 'Detail', 'Ubah']);
  expect(document.querySelectorAll('#page-breadcrumb [aria-current="page"]')).toHaveLength(1);
  view.rerender({ path: '/', list: '/' }); expect(back().hidden).toBe(true);
});
it('leaves a page without the server heading alone', () => {
  expect(hasShellHeading()).toBe(false); renderHook(() => useShellHeading('/baru', '/')); expect(document.body.querySelector('ol')).toBeNull();
});
