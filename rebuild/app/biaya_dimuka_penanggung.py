"""Administrative ownership recovery, independent of the canonical journal writer."""
import hashlib,hmac,json,os,re
from uuid import UUID
from . import biaya_dimuka as prepaid,biaya_dimuka_penanggung_gate as gate,db
from .list_paging import history_sql,page as list_page,offset as list_offset

FIELDS=('csrf','company','permintaan','revisi','basis_penugasan','basis_pengakuan','target','alasan','fingerprint')
Invalid=prepaid.Invalid

def form_values(data):
    from .isian_persediaan import baca_form
    return baca_form(data,FIELDS,(),0,Invalid)

def target(raw):
    try:
        if not isinstance(raw,str)or len(raw)>160:raise ValueError
        actor,role,oid=raw.split('|')
        if not re.fullmatch(r'lajur_[a-z0-9_]{1,55}',role)or not re.fullmatch(r'[1-9][0-9]{0,9}',oid)or int(oid)>4294967295:raise ValueError
        return UUID(actor),role,int(oid)
    except(ValueError,TypeError,AttributeError):raise Invalid('Pilih penanggung jawab aktif dari daftar.')from None

def reason(values):
    raw=values['alasan']
    if not isinstance(raw,str)or not 1<=len(raw.strip())<=240 or any(ord(c)<32 or ord(c)==127 for c in raw):raise Invalid('Isi alasan pengalihan dari 1 sampai 240 karakter, tanpa baris baru.')
    return raw.strip()

def roles():
    # Check through the real transport parser, including duplicate-key rejection.
    try:
        raw=json.loads(os.environ.get('LAJUR_ROLE_PASSWORDS_JSON',''))
        if type(raw)is not dict or len(raw)>1000:raise ValueError
        result=[]
        for role in raw:
            db.role_password(role);result.append(role)
        return result
    except(ValueError,TypeError):raise Invalid('Akses penanggung jawab belum dapat diperiksa. Tidak ada pengalihan disimpan.')from None

TARGETS='''SELECT p.pengguna_id,p.role_name,p.role_oid,u.email
 FROM lajur.prinsipal p JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
 JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.perusahaan t ON t.id=p.perusahaan_id
 JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 WHERE p.perusahaan_id=%s AND p.role_name=ANY(%s::name[])AND m.aktif AND m.peran='admin'AND u.aktif AND t.aktif
 AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
 AND has_database_privilege(r.oid,current_database(),'CONNECT')AND has_schema_privilege(r.oid,'lajur','USAGE')
 AND has_function_privilege(r.oid,'lajur.registri_penanggung_biaya_dimuka40()','EXECUTE')
 AND has_function_privilege(r.oid,'lajur.biaya_dimuka_jatuh_tempo40(integer,uuid[])','EXECUTE')
 AND has_function_privilege(r.oid,'lajur.jalankan_pengakuan40(uuid,integer,integer,uuid,uuid)','EXECUTE')'''

def choices(company,q='',page=1,selected=''):
    if not isinstance(q,str)or len(q)>160 or not 1<=page<=10000:raise Invalid('Pencarian penanggung jawab tidak valid.')
    configured=roles()
    with db.identitas()as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        found=c.execute(TARGETS+" AND u.email ILIKE %s ORDER BY u.email,p.pengguna_id,p.role_name LIMIT 31 OFFSET %s",(company,configured,'%'+q+'%',(page-1)*30)).fetchall()
        more=len(found)>30;found=found[:30]
        if selected:
            actor,role,oid=target(selected)
            if not any((r[0],r[1],r[2])==(actor,role,oid)for r in found):
                extra=c.execute(TARGETS+' AND(p.pengguna_id,p.role_name,p.role_oid)=(%s,%s,%s)',(company,configured,actor,role,oid)).fetchone()
                if extra:found.insert(0,extra)
    return dict(items=[dict(value=str(a)+'|'+r+'|'+str(o),label=email)for a,r,o,email in found],more=more)

def labels(company,actors):
    if not actors:return {}
    with db.identitas()as c:
        c.execute('SET TRANSACTION READ ONLY')
        return dict(c.execute('''SELECT u.id,u.email FROM lajur.pengguna u JOIN lajur.keanggotaan m ON m.pengguna_id=u.id
            WHERE m.perusahaan_id=%s AND u.id=ANY(%s::uuid[])''',(company,list(actors))))

def context(company,row,state):
    actor=UUID(state['penanggung_jawab']['pengguna'])
    with db.identitas()as c:
        c.execute('SET TRANSACTION READ ONLY')
        company_name=c.execute('SELECT nama FROM lajur.perusahaan WHERE id=%s',(company,)).fetchone()
        name=c.execute('SELECT u.email FROM lajur.pengguna u JOIN lajur.keanggotaan m ON m.pengguna_id=u.id WHERE m.perusahaan_id=%s AND u.id=%s',(company,actor)).fetchone()
    return dict(nomor=row['nomor'],referensi=row['referensi'],perusahaan=company_name[0]if company_name else 'Perusahaan ini',dari=name[0]if name else 'Pengguna terdahulu')

def info(conn,company,row,state,*,events=(),versions=()):
    if state.get('pelaksana')=='sistem':return company_info(conn,company,row,state,events=events,versions=versions)
    if not gate.installed(conn):return None
    owner=state['penanggung_jawab'];actor=UUID(owner['pengguna'])
    columns='id,dari_pengguna,ke_pengguna,pengguna_id,alasan,waktu'
    events=[dict(zip(columns.split(','),r,strict=True))for r in conn.execute(history_sql('SELECT '+columns+' FROM lajur.penugasan_biaya_dimuka WHERE akar_id=%s ORDER BY waktu DESC,id DESC LIMIT 100','penanggung_page'),(row['akar_id'],list_offset(list_page('penanggung_page'))))]
    actors={actor,*[e[k]for e in events for k in('dari_pengguna','ke_pengguna','pengguna_id')]};names=labels(company,actors)
    return dict(label=names.get(actor,'Pengguna terdahulu'),events=[dict(e,dari=names.get(e['dari_pengguna'],'Pengguna terdahulu'),ke=names.get(e['ke_pengguna'],'Pengguna terdahulu'),pengalih=names.get(e['pengguna_id'],'Pengguna terdahulu'))for e in events],can_assign=gate.configured()and state['status']=='akses_dijeda'and bool(state['berikutnya']))

def receipt(conn,key,actor):
    columns='id,akar_id,basis_versi,asal_id,permintaan_id,ke_pengguna,ke_prinsipal,ke_oid,alasan,basis_pengakuan,pengguna_id'
    r=conn.execute('SELECT '+columns+' FROM lajur.penugasan_biaya_dimuka WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()
    return dict(zip(columns.split(','),r,strict=True))if r else None

def intent(root,values):
    try:
        key=UUID(values['permintaan']);rev=int(values['revisi'])
        if str(rev)!=values['revisi']or rev<1:raise ValueError
    except(ValueError,TypeError):raise Invalid('Identitas atau versi pengalihan tidak valid.')from None
    actor,role,oid=target(values['target'])
    return(root,rev,prepaid.assignment(values),key,actor,role,oid,reason(values),prepaid.basis(values))

def matches(row,root,values):
    r,rev,assignment,key,a,role,oid,why,basis=intent(root,values)
    return(row['akar_id'],row['basis_versi'],row['asal_id'],row['permintaan_id'],row['ke_pengguna'],row['ke_prinsipal'],row['ke_oid'],row['alasan'],list(row['basis_pengakuan']))==(r,rev,assignment,key,a,role,oid,why,basis)

def preview(conn,active,root,values,secret):
    args=intent(root,values);_,rev,assignment,key,a,role,oid,why,basis=args
    row=prepaid.source(conn,root)
    if not row or row['versi']!=rev:raise Invalid('Dokumen berubah atau tidak tersedia. Buka kembali detail.')
    state=prepaid.status(conn,root)
    current=UUID(state['penugasan'])if state.get('penugasan')else None
    if current!=assignment:raise Invalid('Penanggung jawab sudah berubah. Buka kembali detail; tidak ada perubahan disimpan.')
    if row['aksi']=='hapus'or not state['berikutnya']:raise Invalid('Jadwal sudah selesai atau dihapus; tidak memerlukan pemulihan.')
    if state['otorisasi_aktif']:raise Invalid('Penanggung jawab masih berhak; pemulihan tidak diperlukan.')
    if [e['id']for e in prepaid.current_success(conn,row['id'])]!=basis:raise Invalid('Pengakuan berubah. Buka kembali detail sebelum mengalihkan.')
    # Exact selected user/name/OID + configured transport checked again for POST.
    eligible=choices(active[1],selected=values['target'])['items']
    selected=next((v for v in eligible if v['value']==values['target']),None)
    if not selected:raise Invalid('Penanggung jawab pilihan tidak lagi tersedia atau belum memiliki akses aplikasi yang sah.')
    snap=dict(**context(active[1],row,state),ke=selected['label'],nilai=row['nilai'],diakui=state['diakui'],sisa=state['sisa'],ordinal=state['ordinal_berikutnya'],tanggal=state['berikutnya'],alasan=why)
    signed=json.dumps([*[str(v)if isinstance(v,UUID)else v for v in args[:-1]],[str(v)for v in basis],str(active[0]),str(active[1]),str(active[2]),values['csrf']],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    return dict(snapshot=snap,fingerprint=hmac.new(secret,signed,hashlib.sha256).hexdigest())

def store(conn,root,values):
    return conn.execute('SELECT lajur.alih_penanggung_biaya_dimuka40(%s,%s,%s,%s,%s,%s,%s,%s,%s)',intent(root,values)).fetchone()[0]


def company_info(conn,company,row,state,*,events=(),versions=()):
    first=conn.execute('SELECT pengguna_id FROM lajur.biaya_dimuka WHERE akar_id=%s ORDER BY versi LIMIT 1',(row['akar_id'],)).fetchone()
    actors={first[0],row['pengguna_id'],*[e['pengguna_id']for e in events if e.get('pengguna_id')],*[v['pengguna_id']for v in versions]}
    # Only historical actors referenced by this scoped document are requested.
    with db.identitas()as c:
        c.execute('SET TRANSACTION READ ONLY')
        title=c.execute('SELECT nama FROM lajur.perusahaan WHERE id=%s',(company,)).fetchone()
        names={ident:('Sistem'if kind=='sistem'else email)for ident,email,kind in c.execute('SELECT id,email,jenis_subjek FROM lajur.pengguna WHERE id=ANY(%s::uuid[])',(list(actors),))}
    columns='id,dari_pengguna,ke_pengguna,pengguna_id,alasan,waktu'
    events=[dict(zip(columns.split(','),v,strict=True))for v in conn.execute(history_sql('SELECT '+columns+' FROM lajur.penugasan_biaya_dimuka WHERE akar_id=%s ORDER BY waktu DESC,id DESC LIMIT 100','penanggung_page'),(row['akar_id'],list_offset(list_page('penanggung_page'))))]
    actors={e[k]for e in events for k in('dari_pengguna','ke_pengguna','pengguna_id')}
    old_names=labels(company,actors)
    history=[dict(e,dari=old_names.get(e['dari_pengguna'],'Pengguna terdahulu'),ke=old_names.get(e['ke_pengguna'],'Pengguna terdahulu'),pengalih=old_names.get(e['pengguna_id'],'Pengguna terdahulu'))for e in events]
    return dict(company_owned=True,label='Sistem',can_assign=False,events=history,company=title[0]if title else 'Perusahaan ini',
        created_by=names.get(first[0],'Pengguna terdahulu'),changed_by=names.get(row['pengguna_id'],'Pengguna terdahulu'),actor_names={str(k):v for k,v in names.items()})
