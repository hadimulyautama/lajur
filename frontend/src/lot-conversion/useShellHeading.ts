import { useLayoutEffect } from 'react';

const BASE = '/manufaktur/konversi';
export const hasShellHeading = () => !!document.querySelector('.page-location #page-back');

/** Keeps the server heading in step with client routes: the list is a tab and
 * has no Back, pages below it do. Native links keep the form's unload guard. */
export function useShellHeading(pathname: string, list: string) {
  useLayoutEffect(() => {
    const back = document.querySelector<HTMLAnchorElement>('.page-location #page-back'), crumbs = document.getElementById('page-breadcrumb');
    if (!back || !crumbs) return;
    const record = pathname.match(/^\/dokumen\/([0-9a-f-]{36})(?:\/(ubah|hapus))?$/);
    const label = pathname === '/baru' ? 'Tambah' : !record ? '' : record[2] === 'ubah' ? 'Ubah' : record[2] === 'hapus' ? 'Hapus' : 'Detail';
    const listHref = BASE + (list === '/' ? '' : list.slice(1)), edit = !!record?.[2];
    back.hidden = !label;
    back.setAttribute('href', edit ? BASE + '/dokumen/' + record![1] : label ? listHref : '/manufaktur');
    const trail: [string, string][] = [['Manufaktur', label ? '/manufaktur' : ''], ['Konversi Produk', edit ? listHref : '']];
    if (edit) trail.push(['Detail', '']);
    if (label) trail.push([label, '']);
    crumbs.replaceChildren(...trail.map(([text, href], index) => {
      const item = document.createElement('li'), node = document.createElement(href ? 'a' : 'span');
      node.textContent = text; if (href) node.setAttribute('href', href);
      if (index === trail.length - 1) node.setAttribute('aria-current', 'page');
      item.append(node); return item;
    }));
  }, [pathname, list]);
}
