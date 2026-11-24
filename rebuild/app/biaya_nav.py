"""Navigation shared by the two existing expense entry flows."""

HOME = '/biaya'
NEW = HOME + '/baru'
PAY_LATER = '/biaya-terutang/baru'


def choice(active, later_available):
    back = f'<p><a href="{HOME}">Kembali ke Biaya</a></p>'
    if not later_available:
        return back
    items = []
    for key, url, label in (
        ('sekarang', NEW, 'Bayar sekarang'),
        ('nanti', PAY_LATER, 'Bayar nanti'),
    ):
        current = ' aria-current="page"' if key == active else ''
        items.append(f'<a{current} href="{url}">{label}</a>')
    return (back + '<style>.payment-choice{display:flex;gap:8px;flex-wrap:wrap}'
            '.payment-choice a{display:inline-flex;min-height:44px;align-items:center;'
            'padding:8px 12px;border:1px solid #bbcdc1;border-radius:9px;font-weight:700}'
            '.payment-choice a[aria-current=page]{background:#eaf2ec;color:#214b39;'
            'border-color:#55806a;text-decoration:none}</style><section class="panel" aria-label="Cara pembayaran"><h2>Cara pembayaran</h2>'
            '<p>Untuk biaya yang sudah dibayar, pilih Bayar sekarang. Jika masih menjadi tagihan, pilih Bayar nanti.</p>'
            '<div class="payment-choice">'
            + ''.join(items) + '</div></section>')
