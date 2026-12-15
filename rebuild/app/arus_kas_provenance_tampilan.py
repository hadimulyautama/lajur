"""Standalone private preview of partial source classification; no live host."""
from html import escape
from .arus_kas_provenance import Report,RULESET
from .arus_kas_tampilan import render as base_render
from .neraca_tampilan import money

LABELS={'operating':'Operasi','investing':'Investasi','financing':'Pendanaan','unmapped':'Belum terpetakan','internal':'Transfer internal'}
REASONS={'canonical_source_and_cash_leg_agree':'Dokumen sumber dan kaki kas cocok',
 'all_journal_lines_canonical_cash':'Seluruh jurnal berada dalam kelompok kas kanonis',
 'no_readable_historical_source':'Bukti sumber historis belum tersedia untuk pembaca ini',
 'ambiguous_or_duplicate_provenance':'Hubungan sumber ganda atau bertentangan',
 'unsupported_source_semantics':'Jenis sumber belum memiliki aturan terverifikasi',
 'cash_leg_or_gross_amount_mismatch':'Jumlah sumber dan kaki kas berbeda',
 'source_cash_account_outside_canonical_set':'Akun sumber di luar kelompok kas',
 'source_direction_mismatch':'Arah sumber dan kas tidak sesuai',
 'source_conflicts_with_internal_cash_proof':'Sumber eksternal bertentangan dengan bukti transfer kas'}

def render(report):
    if type(report)is not Report:raise ValueError('Laporan sumber tidak sah.')
    e=lambda x:escape(str(x),quote=True)
    head,sep,_=base_render(report.cash).partition('<body><main>')
    if not sep:raise ValueError('Kerangka preview kas tidak tersedia.')
    status=(str(report.unmapped_count)+' mutasi belum terpetakan'if report.unmapped_count else'Semua mutasi pada snapshot ini memiliki bukti sumber')
    totals=''.join('<section>'+LABELS[k]+'<strong>'+money(report.net(k))+'</strong></section>'for k in('operating','investing','financing'))
    rows=''.join('<tr><th scope="row">'+e(a.movement.day)+'<small>'+e(a.movement.journal)+'</small></th><td>'+LABELS[a.category]+'<small>'+e(REASONS.get(a.reason,'Bukti perlu diperiksa'))+'</small></td><td>'+money(a.movement.debit)+'</td><td>'+money(a.movement.credit)+'</td></tr>'for a in report.assignments)
    c=report.cash
    return head+'<body><main><nav aria-label="Breadcrumb"><span aria-current="page">Arus Kas · Pratinjau provenance privat</span></nav><h1>Arus Kas</h1><p>'+e(c.period.start)+' sampai '+e(c.period.cutoff)+' · Tanggal buku Asia/Jakarta</p><section class="note"><b role="status">'+status+'</b><p>Pembaca sumber masih mencakup sebagian jalur. Mutasi ambigu tetap terlihat; tidak ada biaya atau jurnal baru yang dibuat.</p></section><div class="totals">'+totals+'</div><section><p>Saldo awal: '+money(c.opening)+'</p><p>Belum terpetakan: '+money(report.debit('unmapped'))+' masuk / '+money(report.credit('unmapped'))+' keluar</p><p>Transfer internal: '+money(report.debit('internal'))+' masuk / '+money(report.credit('internal'))+' keluar</p><p>Perubahan seluruh kas: '+money(c.net)+'</p><p>Saldo akhir: '+money(c.closing)+'</p><p>Kontrol saldo: '+money(report.difference)+'</p></section><section><table><caption>Bukti per jurnal kas</caption><thead><tr><th>Tanggal / jurnal</th><th>Klasifikasi dan bukti</th><th>Debit kas</th><th>Kredit kas</th></tr></thead><tbody>'+rows+'</tbody></table><small>Ruleset: '+e(RULESET)+'</small><small>Fingerprint klasifikasi: '+e(report.fingerprint)+'</small><small>Fingerprint ledger: '+e(c.ledger_fingerprint)+'</small></section></main></body></html>'
