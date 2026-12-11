"""Bounded recipient lookup for existing expense forms; no writes or new rules."""
from uuid import UUID


def page(conn, company, q='', number=1, selected=''):
    if type(q) is not str or len(q)>100 or any(ord(c)<32 or 127<=ord(c)<=159 for c in q):
        raise ValueError('Pencarian penerima tidak valid.')
    if type(number) is not int or not 1<=number<=10000:
        raise ValueError('Halaman penerima tidak valid.')
    try:
        chosen=UUID(selected) if selected else None
    except (ValueError,TypeError,AttributeError):
        raise ValueError('Pilihan penerima tidak valid.') from None
    rows=conn.execute('''SELECT id::text,nama FROM lajur.kontak
      WHERE perusahaan_id=%s AND aktif AND strpos(lower(nama),lower(%s))>0
      ORDER BY lower(nama),id LIMIT 21 OFFSET %s''',(company,q,(number-1)*20)).fetchall()
    retained=conn.execute('''SELECT id::text,nama FROM lajur.kontak
      WHERE perusahaan_id=%s AND id=%s''',(company,chosen)).fetchone() if chosen else None
    return dict(items=[dict(value=ident,label=name)for ident,name in rows[:20]],
                page=number,more=len(rows)>20,
                selected_extra=dict(value=retained[0],label=retained[1])if retained else None)
