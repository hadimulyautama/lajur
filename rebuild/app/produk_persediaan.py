"""One product/profile transaction using the existing audited PostgreSQL writers.

A signed form binds the base revisions. Fresh composite saves create one profile
revision, including unchanged mappings, to leave a stable replay receipt. Replay
never writes or restores a subsequently changed profile. No stock/journal event.
"""
import base64
import hashlib
import hmac
import json
import re
from uuid import UUID
from . import produk,persediaan,persediaan_gate

FIELDS=('profil_aset','profil_hpp','profil_revisi','profil_aktif','profil_kontrak')
Invalid=produk.IsianTidakValid
class Conflict(Invalid):pass


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True)

def _mac(raw):
    from . import web
    return hmac.new(web._settings()[1],b'lajur/product-inventory/form/v1\0'+raw,hashlib.sha256).hexdigest()


def _context(active,ident,revision,profile_revision,formula_revision=None,key=None):
    return dict(v=1,actor=str(active[0]),company=str(active[1]),session=active[2],product=str(ident),
        revision=revision,profile_revision=profile_revision,formula_revision=formula_revision,request=None if key is None else str(key))


def token(active,ident,revision,profile_revision,formula_revision=None,key=None):
    raw=canonical(_context(active,ident,revision,profile_revision,formula_revision,key)).encode('ascii')
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')+'.'+_mac(raw)


def capture(data,values):
    for name in FIELDS:
        entries=data.getlist(name)
        if len(entries)>1 or any(not isinstance(x,str) for x in entries):raise Invalid('Isian persediaan tidak lengkap atau berulang.')
        values[name]=entries[0].strip() if entries else ''
    return values


def validate(active,ident,revision,values,formula_revision=None,key=None):
    try:
        rawsig=values['profil_kontrak']
        if not isinstance(rawsig,str) or len(rawsig)>2048:raise ValueError
        encoded,sig=rawsig.split('.')
        raw=base64.b64decode(encoded+'='*((-len(encoded))%4),altchars=b'-_',validate=True)
        if not hmac.compare_digest(_mac(raw),sig):raise ValueError
        claims=json.loads(raw)
        p_rev=claims['profile_revision']
        if type(p_rev) is not int or not 0<=p_rev<2147483647:raise ValueError
        if claims!=_context(active,ident,revision,p_rev,formula_revision,key):raise ValueError
        if values['profil_revisi']!=str(p_rev):raise ValueError
    except (KeyError,ValueError,TypeError,UnicodeError):
        raise Conflict('Formulir produk telah berubah atau berasal dari sesi lain. Isian tetap; buka detail terbaru di tab lain sebelum menyimpan.') from None
    if values['jenis']=='jasa':
        if p_rev or values['profil_aset'] or values['profil_hpp'] or values['profil_aktif'] not in ('','1'):
            raise Invalid('Jasa tidak memakai profil persediaan. Kosongkan akun persediaan dan HPP.')
        return p_rev,None
    if values['profil_aktif'] not in ('0','1') or (p_rev==0 and values['profil_aktif']!='1'):
        raise Invalid('Barang baru mempunyai persediaan aktif. Periksa status profil existing.')
    for name in ('profil_aset','profil_hpp'):
        if not produk.KODE_AKUN.fullmatch(values[name]):raise Invalid('Pilih akun persediaan (aset) dan akun HPP (beban) pada bagian Persediaan dan HPP.')
    return p_rev,(values['profil_aset'],values['profil_hpp'],values['profil_aktif']=='1')


def load(conn,active,ident,revision,values,*,formula_revision=None,key=None,issue_context=True):
    """Never replace submitted fields or mint a new context after validation failure."""
    installed=persediaan_gate.installed(conn)
    if not installed or not persediaan_gate.ready(conn):
        if issue_context:
            values.setdefault('profil_revisi','0')
            values.setdefault('profil_aset','');values.setdefault('profil_hpp','');values.setdefault('profil_aktif','1')
            values['profil_kontrak']=token(active,ident,revision,0,formula_revision,key)
        return dict(available=False,accounts=[],locked=False)
    profile=conn.execute('SELECT revisi,akun_persediaan,akun_hpp,aktif FROM lajur.profil_persediaan WHERE produk_id=%s',(ident,)).fetchone()
    if issue_context:
        p_rev=profile[0] if profile else 0
        values.update(profil_revisi=str(p_rev),profil_aset=profile[1] if profile else '',profil_hpp=profile[2] if profile else '',
            profil_aktif=('1' if profile[3] else '0') if profile else '1',
            profil_kontrak=token(active,ident,revision,p_rev,formula_revision,key))
    selected=[values.get('profil_aset',''),values.get('profil_hpp','')]
    # Bounded suggestions plus exact submitted/archived selections; never choose an account.
    accounts=conn.execute("""WITH suggestions AS(
      SELECT r.kode,r.nama,r.kategori,r.aktif FROM lajur.rekening r
      WHERE r.aktif AND r.saldo_normal='debit' AND r.kategori IN('aset','beban')
      AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode) AND c.aktif)
      ORDER BY r.kode LIMIT 202)
      SELECT * FROM suggestions UNION SELECT kode,nama,kategori,aktif FROM lajur.rekening WHERE kode=ANY(%s::text[]) ORDER BY kode""",(selected,)).fetchall()
    locked=bool(profile and conn.execute('SELECT EXISTS(SELECT FROM lajur.akar_saldo_awal_stok WHERE produk_id=%s) OR EXISTS(SELECT FROM lajur.peristiwa_stok WHERE produk_id=%s AND kelas_urutan=1)',(ident,ident)).fetchone()==(True,))
    return dict(available=True,accounts=accounts,locked=locked,exists=bool(profile))


def lock(conn,company,ident):
    conn.execute('SELECT pg_advisory_xact_lock_shared(714602983771::bigint)')
    conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s::text||%s::text,5))',(company,ident))


def check_replay(conn,ident,p_rev,desired,*,actor_expected=None,master=None):
    row=conn.execute('SELECT pengguna_id,waktu,snapshot FROM lajur.audit_profil_persediaan WHERE produk_id=%s AND revisi=%s',(ident,p_rev+1)).fetchone()
    if not row:raise Conflict('Penyimpanan ulang tidak cocok dengan profil produk yang tersimpan. Tidak ada perubahan disimpan; buka detail terbaru.')
    actor,at,snap=row
    if actor_expected is not None and actor!=actor_expected:raise Conflict('Hasil penyimpanan ini berasal dari pengguna lain. Buka detail terbaru.')
    if (snap['akun_persediaan'],snap['akun_hpp'],snap['aktif'])!=desired:
        raise Conflict('Permintaan yang sama tidak dapat dipakai untuk akun atau status persediaan yang berbeda.')
    if master and (actor,at)!=(master[0],master[1]):
        raise Conflict('Profil tidak berasal dari penyimpanan formula yang sama. Buka formulir terbaru untuk melengkapinya.')


def save_profile(conn,ident,p_rev,desired):
    row=conn.execute('SELECT revisi FROM lajur.profil_persediaan WHERE produk_id=%s',(ident,)).fetchone()
    if (row[0] if row else 0)!=p_rev:
        raise Conflict('Profil persediaan sudah diubah dari halaman lain. Tidak ada perubahan produk atau formula disimpan; buka detail terbaru.')
    conn.execute('SELECT lajur.simpan_profil_persediaan(%s,%s,%s,%s,%s)',(ident,p_rev,*desired))


def ordinary(conn,active,ident,revision,values,store):
    if conn.autocommit:raise Invalid('Penyimpanan terpadu memerlukan satu transaksi; belum ada perubahan disimpan.')
    p_rev,desired=validate(active,ident,revision,values)
    if desired is None:return store(conn,ident,revision,values)
    if not persediaan_gate.enabled() or not persediaan_gate.ready(conn):raise Invalid('Penyimpanan persediaan sedang dijeda. Produk belum disimpan; isian tetap.')
    # Must match the canonical authority -> product lock ordering before classifying replay.
    lock(conn,active[1],ident)
    row=conn.execute('SELECT revisi FROM lajur.produk WHERE id=%s',(ident,)).fetchone()
    replay=bool(row and row[0]==revision+1)
    store(conn,ident,revision,values)  # Canonical writer validates product equality on replay.
    if replay:check_replay(conn,ident,p_rev,desired,actor_expected=active[0])
    else:save_profile(conn,ident,p_rev,desired)


def manufacturing(conn,active,ident,revision,formula_revision,key,product,formula,values):
    from psycopg.types.json import Jsonb
    if conn.autocommit:raise Invalid('Penyimpanan terpadu memerlukan satu transaksi; belum ada perubahan disimpan.')
    p_rev,desired=validate(active,ident,revision,values,formula_revision,key)
    if desired is None:raise Invalid('Produk manufaktur harus berupa Barang dengan profil persediaan.')
    known=conn.execute('SELECT pengguna_id,waktu FROM lajur.audit_produk_manufaktur WHERE permintaan_id=%s',(key,)).fetchone()
    if not known and (not persediaan_gate.enabled() or not persediaan_gate.ready(conn)):
        raise Invalid('Penyimpanan persediaan sedang dijeda. Produk belum disimpan; isian tetap.')
    # FIRST writer: master28 requires a fresh transaction without XID/exclusive advisory locks.
    conn.execute('SELECT lajur.simpan_produk_manufaktur(%s,%s,%s,%s,%s,%s)',(ident,key,revision,formula_revision,Jsonb(product),Jsonb(formula))).fetchone()
    # master28 rejects an assigned XID on entry. A fresh master INSERT assigns
    # one; a known-key replay only reads and locks. Classify AFTER the request
    # lock, so two concurrent identical POSTs do not both take the fresh path.
    replay=conn.execute('SELECT pg_current_xact_id_if_assigned() IS NULL').fetchone()==(True,)
    if replay:
        receipt=conn.execute('SELECT pengguna_id,waktu FROM lajur.audit_produk_manufaktur WHERE permintaan_id=%s',(key,)).fetchone()
        if not receipt:raise Conflict('Hasil penyimpanan belum dapat dicocokkan. Tidak ada perubahan disimpan.')
        check_replay(conn,ident,p_rev,desired,actor_expected=active[0],master=receipt)
    else:
        save_profile(conn,ident,p_rev,desired)
        receipt=conn.execute('SELECT pengguna_id,waktu FROM lajur.audit_produk_manufaktur WHERE permintaan_id=%s',(key,)).fetchone()
        if not receipt:raise Conflict('Receipt formula belum lengkap. Tidak ada perubahan disimpan.')
        check_replay(conn,ident,p_rev,desired,actor_expected=active[0],master=receipt)


def panel(values,inventory=None,*,suffix='form'):
    from .produk_web import text,field,select,datalist
    inventory=inventory or {};accounts=inventory.get('accounts',[]);locked=inventory.get('locked',False)
    hidden=''.join('<input type="hidden" name="'+n+'" value="'+text(values.get(n,''))+'">' for n in ('profil_revisi','profil_kontrak'))
    fields=''
    for name,label,category,note in (
      ('profil_aset','Akun persediaan (aset)','aset','Nilai barang milik perusahaan dicatat pada akun ini.'),
      ('profil_hpp','Akun HPP (beban)','beban','Biaya barang yang terjual dibukukan ke akun ini. Nilainya dihitung dari stok, bukan harga beli.')):
        selected=next((r for r in accounts if r[0]==values.get(name)),None)
        fields+='<div>'+field(name,label,values,'list="'+name+'-'+suffix+'" maxlength="40" autocomplete="off"'+(' readonly aria-readonly="true"' if locked else ''))
        fields+=datalist(name+'-'+suffix,((r[0],r[0]+' · '+r[1]) for r in accounts if r[2]==category))
        fields+='<small data-profile-name="'+name+'">'+text(selected[0]+' · '+selected[1] if selected else 'Pilih kode akun aktif yang sesuai.')+'</small><p class="note">'+note+'</p></div>'
    status=values.get('profil_aktif','1')
    if inventory.get('exists'):
        state=select('profil_aktif','Status profil persediaan',[('1','Aktif'),('0','Diarsipkan')],status)
    else:
        state='<input type="hidden" name="profil_aktif" value="1"><p>Persediaan aktif setelah disimpan.</p>'
    notice='<p class="notice">Pemetaan akun terkunci karena sudah digunakan pada transaksi persediaan.</p>' if locked else ''
    if inventory.get('available') is False:notice+='<p role="status">Pencatatan persediaan belum siap. Barang tidak akan disimpan tanpa profil.</p>'
    if inventory.get('available') and not inventory.get('exists'):notice+='<p>Lengkapi akun persediaan dan HPP agar barang dapat dipakai pada transaksi stok.</p>'
    return hidden+'<section class="panel" data-product-inventory><h2>Persediaan dan HPP</h2>'+notice+'<div class="form-grid">'+fields+'</div>'+state+'<p class="note">Menyimpan produk menyiapkan pencatatan persediaan. Belum menambah stok atau membuat jurnal.</p><p class="note">Untuk Jasa, akun dan profil persediaan tidak digunakan.</p></section>'


SCRIPT=r'''<script>(()=>{
 for(const form of document.querySelectorAll('form.forms')){
  const panel=form.querySelector('[data-product-inventory]');if(!panel||panel.dataset.bound)continue;panel.dataset.bound='1';
  const kind=form.elements.namedItem('jenis');
  const inputs=[...panel.querySelectorAll('input,select')];
  function sync(){const goods=kind?.value==='barang';panel.hidden=!goods;for(const input of inputs){input.disabled=!goods;if(input.name==='profil_aset'||input.name==='profil_hpp')input.required=goods;}}
  kind?.addEventListener('change',sync);sync();
  for(const name of ['profil_aset','profil_hpp']){
   const input=form.elements.namedItem(name),label=panel.querySelector('[data-profile-name="'+name+'"]');
   function show(){const options=input.list?.options||[];const found=[...options].find(x=>x.value===input.value);label.textContent=found?.label||'Kode akun akan diperiksa saat Simpan.';}
   input.addEventListener('input',show);
  }
 }
})();</script>'''
