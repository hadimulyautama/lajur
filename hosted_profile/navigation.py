"""Staff menu based on the 0.27 product menu, with unavailable actions closed."""
from django.utils.html import format_html, format_html_join
from .company_context import draft_access

# Original destinations and labels retained for parity review. They are not
# exposed as links until their native hosted adapters and permissions pass.
PRODUCT_MENU = (('/trade?side=sale&kind=invoice', 'Penjualan'), ('/documents?kind=invoice', 'Histori tagihan jasa'), ('/trade?side=purchase', 'Pembelian'), ('/billing-groups?side=sale', 'Tagihan gabungan Lajur'), ('/contracts', 'Penagihan bertahap'), ('/budgets', 'Anggaran'), ('/approvals', 'Approval'), ('/inventory', 'Inventori & produksi'), ('/variants', 'Varian produk'), ('/quotas', 'Kuota gudang'), ('/assets', 'Aset tetap'), ('/bank', 'Kas & rekonsiliasi'), ('/providers', 'Adapter simulasi'), ('/commissions', 'Komisi penjualan'), ('/claims', 'Klaim & biaya tertunda'), ('/documents?kind=expense', 'Biaya'), ('/documents?kind=manual', 'Jurnal umum'), ('/reports', 'Laporan'), ('/catalog', 'Katalog laporan'), ('/live-profit', 'Laba rugi langsung'), ('/periods', 'Periode & pembukaan'), ('/accounts', 'Bagan akun'), ('/contacts', 'Kontak'), ('/products', 'Produk'), ('/master', 'Master lanjutan'), ('/settings', 'Pengaturan'), ('/configuration', 'Konfigurasi'), ('/notifications', 'Notifikasi lokal'), ('/templates', 'Layout & template'), ('/layouts', 'Layout laporan & barcode'), ('/files', 'Lampiran'), ('/staging', 'Staging sintetis'), ('/company/users', 'Anggota & peran'), ('/audit', 'Jejak audit'), ('/scope', 'Cakupan & tahap'), ('/help', 'Bantuan'))


def menu(member):
    can_edit = draft_access(member)[1]
    draft = format_html('<li><a href="{}">{}</a></li>','/manual-drafts','Draf jurnal') if can_edit else ''
    report = ''
    if can_edit:
        try:
            from .registry import current_registry
            registry=current_registry()
            matches=[b for b in registry.reader_bindings if (b.actor,b.company)==(str(member.user_id),str(member.company_id))]
            if len(matches)==1:
                report=format_html('<li><a href="{}">{}</a></li>','/reports/trial','Neraca Saldo')
        except Exception:
            pass
    pending = format_html_join('', '<li>{} — belum aktif</li>', ((label,) for _path,label in PRODUCT_MENU))
    return format_html('<nav aria-label="Navigasi utama"><ul><li><a href="/">Ringkasan</a></li>{}'
        '<li><a href="/companies">Ganti perusahaan</a></li>{}</ul>'
        '<details><summary>Modul lain — belum aktif</summary><ul>{}</ul></details></nav>', draft, report, pending)
