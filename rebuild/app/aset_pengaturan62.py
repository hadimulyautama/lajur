"""Explicit, versioned account mapping for one asset; never writes a journal."""
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from . import aset_register,aset_adapter62 as release62
from .kas_bank import KELOMPOK

Invalid=aset_register.Invalid
ACCOUNTS=('akun_aset','akun_dp','akun_utang','akun_beban','akun_akumulasi')
FIELDS=(*ACCOUNTS,'referensi')
COMMON=('csrf','company','permintaan','revisi')


def parse(form):
    pairs=list(form.multi_items());expected=set((*COMMON,*FIELDS))
    if len(pairs)!=len(expected)or {k for k,v in pairs}!=expected or any(type(v)is not str for k,v in pairs):
        raise Invalid('Isian pemetaan akun tidak sesuai atau berulang.')
    values=dict(pairs)
    try:
        for key in('company','permintaan'):values[key]=str(UUID(values[key]))
        if not re.fullmatch(r'0|[1-9][0-9]{0,8}',values['revisi']):raise ValueError
    except(ValueError,TypeError):raise Invalid('Identitas pemetaan akun tidak sah.')from None
    data={key:values[key].strip()for key in FIELDS}
    for key in ACCOUNTS:
        if len(data[key])>80 or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in data[key]):
            raise Invalid('Pilih akun yang sah untuk '+key+'.')
    if not all(data[key]for key in('akun_aset','akun_dp','akun_utang')):
        raise Invalid('Pilih akun aset tetap, uang muka dan utang.')
    if bool(data['akun_beban'])!=bool(data['akun_akumulasi']):
        raise Invalid('Akun beban dan akumulasi penyusutan harus dipilih bersama.')
    if not 1<=len(data['referensi'])<=240 or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in data['referensi']):
        raise Invalid('Isi dasar atau referensi pemetaan akun.')
    # SQL stores optional account pairs as NULL; display retains the user's text.
    for key in('akun_beban','akun_akumulasi'):data[key]=data[key]or None
    return values,data


def facts(conn,asset):
    if not release62.formal(conn):raise Invalid('Pemetaan akun Aset Tetap belum tersedia.')
    item=aset_register.get(conn,asset)
    if item is None:raise Invalid('Aset tidak ditemukan.')
    row=conn.execute('''SELECT to_jsonb(p)FROM lajur.profil_akun_aset62 p
 WHERE p.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND p.aset_id=%s
 ORDER BY p.revisi DESC LIMIT 1''',(asset,)).fetchone()
    profile=row[0]if row else None
    choices=[]
    for row in conn.execute(KELOMPOK+'''SELECT r.kode,r.nama,r.kategori,r.saldo_normal,r.kode IN(SELECT kode FROM kas),
 EXISTS(SELECT FROM lajur.profil_persediaan p WHERE(p.perusahaan_id,p.akun_persediaan)=(r.perusahaan_id,r.kode))
 OR EXISTS(SELECT FROM lajur.peristiwa_stok p WHERE(p.perusahaan_id,p.akun_persediaan)=(r.perusahaan_id,r.kode))
 FROM lajur.rekening r WHERE r.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening child WHERE(child.perusahaan_id,child.induk_kode)=(r.perusahaan_id,r.kode)AND child.aktif)
 ORDER BY r.kode'''):
        value=dict(zip(('kode','nama','kategori','saldo_normal','kas','persediaan'),row))
        asset_ok=value['kategori']=='aset'and value['saldo_normal']=='debit'and not value['kas']and not value['persediaan']
        value.update(allowed_aset=asset_ok,allowed_dp=asset_ok,
                     allowed_utang=value['kategori']=='liabilitas'and value['saldo_normal']=='kredit',
                     allowed_beban=value['kategori']=='beban'and value['saldo_normal']=='debit',
                     allowed_akumulasi=value['kategori']=='aset'and value['saldo_normal']=='kredit'and not value['kas']and not value['persediaan'])
        choices.append(value)
    finance,has_plan=conn.execute('''SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat e
 JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND h.aset_id=%s AND e.jenis<>'buat')
 OR EXISTS(SELECT FROM lajur.entry_susut_kandidat e
 WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND e.aset_id=%s),
 EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat p WHERE p.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND p.aset_id=%s)''',(asset,asset,asset)).fetchone()
    can_add=bool(finance and profile and not profile.get('akun_beban')and not profile.get('akun_akumulasi')and not has_plan)
    return dict(asset=item,profile=profile,revision=profile['revisi']if profile else 0,choices=choices,locked=bool(finance and not can_add),core_locked=bool(finance),can_add_depreciation_accounts=can_add)


def save(conn,asset,values,data):
    if not release62.formal(conn):raise Invalid('Pemetaan akun Aset Tetap belum tersedia.')
    return conn.execute('SELECT lajur.simpan_profil_akun_aset62(%s,%s,%s,%s)',
        (asset,UUID(values['permintaan']),int(values['revisi']),Jsonb(data))).fetchone()[0]


def receipt(conn,asset,key):
    """Read the immutable saved revision for this exact request, not the latest."""
    if not release62.formal(conn):raise Invalid('Pemetaan akun Aset Tetap belum tersedia.')
    row=conn.execute('''SELECT revisi,referensi,waktu,pengguna_id FROM lajur.profil_akun_aset62
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND aset_id=%s AND permintaan_id=%s''',
        (asset,UUID(str(key)))).fetchone()
    return dict(zip(('revisi','referensi','waktu','pengguna_id'),row))if row else None
