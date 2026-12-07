"""Closed recurring-expense form transport and presentation; never posts or runs jobs."""
from datetime import date,datetime
from html import escape
import json,re
from urllib.parse import parse_qsl
from uuid import UUID
from zoneinfo import ZoneInfo
from . import biaya69_tampilan as ui69
from .dokumen_biaya import DokumenTidakValid,MAX_ITEM
from .dokumen_biaya_form import MAX_BODY,_select,pembayaran_ui
from .dokumen_biaya_interaksi import FORM_BEHAVIOR
from .jurnal import nilai_minor,JurnalTidakValid

BASE='/biaya/berulang'
HEADER={'mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda'}
CONTEXT={'csrf','company','request_key','revisi','ui_pembayaran','aksi','q'}
ROW={'penerima','uraian','akun_beban','jumlah','tag','tempo_hari'}
COMPAT={'mode_bayar':'terutang','akun_kas':'','jatuh_tempo':'','mode_pajak':'tanpa_pajak','versi_pajak':'','kredit_ppn':''}
ROW_KEY=re.compile(r'item\[([1-9][0-9]?)\]\[([a-z_]+)\]')
ACTION=re.compile(r'(salin|hapus):([1-9][0-9]?)')
TAX_MODES=('tanpa_pajak','termasuk','belum_termasuk')
TAX_FIELDS={'pajak_id'}
PAYMENT_COMPAT={k:v for k,v in COMPAT.items()if k not in('mode_pajak','kredit_ppn')}


def read_body(body,*,preview=False):
    """Retain raw editable fields; validation/normalization is a separate step."""
    if type(body)is not bytes or len(body)>MAX_BODY:raise DokumenTidakValid('Formulir Biaya Berulang terlalu besar.')
    try:pairs=parse_qsl(body.decode('ascii'),keep_blank_values=True,strict_parsing=True,errors='strict',max_num_fields=MAX_ITEM*(len(ROW)+len(COMPAT)+len(TAX_FIELDS))+len(HEADER)+len(CONTEXT))
    except(ValueError,UnicodeError):raise DokumenTidakValid('Format formulir Biaya Berulang tidak valid.')from None
    if len({k for k,v in pairs})!=len(pairs):raise DokumenTidakValid('Kolom formulir tidak boleh dikirim dua kali.')
    values={};context={};rows={}
    for key,value in pairs:
        if key in HEADER:values[key]=value
        elif key in CONTEXT:context[key]=value
        else:
            match=ROW_KEY.fullmatch(key)
            if match is None or int(match[1])>MAX_ITEM or match[2]not in ROW|set(COMPAT)|TAX_FIELDS:raise DokumenTidakValid('Kolom item Biaya Berulang tidak dikenal.')
            rows.setdefault(int(match[1]),{})[match[2]]=value
    if type(preview)is not bool:raise DokumenTidakValid('Konteks pratinjau tidak valid.')
    required=HEADER-{'tanpa_akhir','terapkan_tertunda'}
    identity={'csrf','company','request_key','revisi'}
    if not preview:identity.add('ui_pembayaran')
    if not required<=values.keys()or not identity<=context.keys()or not rows:raise DokumenTidakValid('Lengkapi identitas jadwal dan item biaya.')
    if preview:
        if context.get('aksi')!='periksa':raise DokumenTidakValid('Pratinjau hanya menerima periksa isian.')
        # Shared live preview drops this ephemeral UI hint, never financial fields.
        context.setdefault('ui_pembayaran','{}')
    if sorted(rows)!=list(range(1,len(rows)+1)):raise DokumenTidakValid('Urutan item Biaya Berulang tidak lengkap.')
    for i,row in rows.items():
        if not ROW|set(COMPAT)<=row.keys()<=ROW|set(COMPAT)|TAX_FIELDS or any(row[k]!=v for k,v in PAYMENT_COMPAT.items())or row['mode_pajak']not in TAX_MODES:
            raise DokumenTidakValid('Item '+str(i)+': pilih Bayar Nanti dan pengaturan pajak yang sah.')
        if row['mode_pajak']=='tanpa_pajak'and(row.get('pajak_id','')or row['kredit_ppn']):
            raise DokumenTidakValid('Item '+str(i)+': kosongkan pajak pembelian dan perlakuan PPN pada item tanpa pajak.')
        row['tag']=[part.strip()for part in row['tag'].split(',')if part.strip()]
    for key in('tanpa_akhir','terapkan_tertunda'):
        values.setdefault(key,'')
        if values[key]not in('','1'):raise DokumenTidakValid('Pilihan jadwal tidak valid.')
    if context.get('aksi','')not in('','periksa','cari','tambah','simpan_jadwal')and not ACTION.fullmatch(context.get('aksi','')):raise DokumenTidakValid('Tindakan Biaya Berulang tidak dikenal.')
    values['items']=[rows[i]for i in sorted(rows)]
    return values,context


def _text(value,label,maximum,required=True):
    if type(value)is not str or any(ord(c)<32 or 127<=ord(c)<=159 for c in value)or len(value)>maximum or(required and not value.strip()):raise DokumenTidakValid('Periksa '+label+'.')
    return value.strip()


def _integer(value,label,minimum,maximum):
    if type(value)is not str or not re.fullmatch(r'0|[1-9][0-9]*',value)or len(value)>10 or not minimum<=int(value)<=maximum:raise DokumenTidakValid('Periksa '+label+'.')
    return int(value)


def normalize(values):
    """Produce only the declared58 raw shape, with no form/transport identity."""
    if type(values)is not dict or values.keys()!=HEADER|{'items'}:raise DokumenTidakValid('Kolom jadwal tidak lengkap atau tidak dikenal.')
    try:
        start=date.fromisoformat(values['mulai'])
        if start.isoformat()!=values['mulai']or start<date(1900,1,1):raise ValueError
        if values['tanpa_akhir']not in('','1')or values['terapkan_tertunda']not in('','1'):raise ValueError
        if values['tanpa_akhir']=='1':
            if values['selesai']:raise DokumenTidakValid('Kosongkan tanggal selesai saat memilih Tanpa tanggal selesai.')
            end=None
        else:
            end=date.fromisoformat(values['selesai'])
            if end.isoformat()!=values['selesai']or end<start:raise ValueError
    except(TypeError,ValueError):raise DokumenTidakValid('Isi tanggal mulai dan tanggal selesai yang sah; selesai tidak boleh sebelum mulai.')from None
    items=values['items']
    if type(items)is not list or not 1<=len(items)<=MAX_ITEM:raise DokumenTidakValid('Isi 1 sampai '+str(MAX_ITEM)+' item biaya.')
    output=[];total=0
    for i,row in enumerate(items,1):
        try:
            if type(row)is not dict or not ROW|set(COMPAT)<=row.keys()<=ROW|set(COMPAT)|TAX_FIELDS or any(row[k]!=v for k,v in PAYMENT_COMPAT.items()):raise DokumenTidakValid('Hanya Bayar Nanti dengan pengaturan pajak yang sah yang didukung.')
            mode=row['mode_pajak']
            if mode not in TAX_MODES:raise DokumenTidakValid('Pilih Tanpa pajak, Harga termasuk pajak, atau Harga belum termasuk pajak.')
            tax={}
            if mode=='tanpa_pajak':
                if row.get('pajak_id','')or row['kredit_ppn']:raise DokumenTidakValid('Kosongkan pajak pembelian dan perlakuan PPN untuk item tanpa pajak.')
            else:
                try:tax_id=str(UUID(row.get('pajak_id','')))
                except(ValueError,TypeError,AttributeError):raise DokumenTidakValid('Pilih pajak pembelian dari katalog perusahaan.')from None
                if tax_id!=row['pajak_id']or row['kredit_ppn']not in('masukan','beban'):raise DokumenTidakValid('Pilih pajak pembelian dan perlakuan PPN yang sah.')
                tax=dict(pajak_id=tax_id,kredit_ppn=row['kredit_ppn'])
            receiver=str(UUID(row['penerima']))
            if receiver!=row['penerima']:raise ValueError
            amount=row['jumlah']
            if type(amount)is not str or not re.fullmatch(r'[0-9]{1,13}(?:[.][0-9]{1,2})?',amount)or not 1<=nilai_minor(amount)<=100000000000000:raise ValueError
            total+=nilai_minor(amount)
            if total>100000000000000:raise DokumenTidakValid('Total biaya melebihi batas nominal.')
            tags=row['tag']
            if type(tags)is not list or len(tags)>8:raise DokumenTidakValid('Pilih paling banyak 8 tag.')
            output.append(dict(penerima=receiver,uraian=_text(row['uraian'],'uraian',420),akun_beban=_text(row['akun_beban'],'akun beban',200),jumlah=amount,tag=[_text(t,'tag',40)for t in tags],tempo_hari=_integer(row['tempo_hari'],'tempo pembayaran',0,2147483647),mode_bayar='terutang',mode_pajak=mode,**tax))
        except(ValueError,TypeError,JurnalTidakValid)as exc:raise DokumenTidakValid('Item '+str(i)+': '+(str(exc)if isinstance(exc,DokumenTidakValid)else'periksa penerima, nominal dan tempo pembayaran.'))from None
    has_tax=any(row['mode_pajak']!='tanpa_pajak'for row in output)
    result=dict(mulai=start.isoformat(),interval_bulan=_integer(values['interval_bulan'],'interval 1 sampai 120 bulan',1,120),selesai=end.isoformat()if end else None,tanpa_akhir=end is None,referensi=_text(values['referensi'],'referensi/keterangan jadwal',160,required=has_tax),terapkan_tertunda=values['terapkan_tertunda']=='1',item=output)
    if has_tax:result['kontrak']=59
    return result


def _hidden(name,value):return '<input type="hidden" name="'+escape(name,quote=True)+'" value="'+escape(str(value),quote=True)+'">'


def _input(name,label,value='',settings='',*,scope='ulang'):
    ident=scope+'-'+re.sub(r'[^a-zA-Z0-9_-]','-',name)
    return '<label for="'+ident+'">'+label+'<input id="'+ident+'" name="'+escape(name,quote=True)+'" value="'+escape(str(value),quote=True)+'"'+settings+'></label>'


def _row(index,row,choices,*,scope,count,focus,allow_tax=False):
    prefix='item['+str(index)+']'
    def input_(name,label,default='',settings=''):
        return _input(prefix+'['+name+']',label,row.get(name,default),settings,scope=scope)
    def select_(name,label,group,placeholder):
        return _select(prefix+'['+name+']',label,row.get(name,''),[('',placeholder),*choices.get(group,[])],scope=scope)
    show_tax=allow_tax or row.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'
    fixed_fields=PAYMENT_COMPAT if show_tax else COMPAT
    fixed=''.join('<div class="biaya-field" hidden>'+_hidden(prefix+'['+name+']',row.get(name,default))+'</div>'for name,default in fixed_fields.items())
    tax_controls=''
    if show_tax:
        tax_controls=(_select(prefix+'[mode_pajak]','Pajak item',row.get('mode_pajak','tanpa_pajak'),[('tanpa_pajak','Tanpa pajak'),('termasuk','Harga termasuk pajak'),('belum_termasuk','Harga belum termasuk pajak')],scope=scope)
            +select_('pajak_id','Pajak pembelian','pajak_berulang','Pilih bila memakai pajak')
            +_select(prefix+'[kredit_ppn]','Perlakuan PPN',row.get('kredit_ppn',''),[('','Pilih bila memakai pajak'),('beban','Bagian dari biaya'),('masukan','Catat sebagai PPN Masukan')],scope=scope))
    actions=''
    if count<MAX_ITEM:
        actions+='<button name="aksi" value="salin:'+str(index)+'" formnovalidate>Salin pilihan item '+str(index)+'</button>'
    if count>1:
        actions+='<button name="aksi" value="hapus:'+str(index)+'" formnovalidate>Hapus item '+str(index)+'</button>'
    return (
        '<fieldset class="biaya-item" id="'+scope+'-item-'+str(index)+'" tabindex="-1">'
        '<legend>Item biaya '+str(index)+'</legend><div class="form-grid biaya-item-main">'
        +select_('penerima','Penerima','penerima','Pilih penerima')
        +input_('uraian','Uraian',settings=' maxlength="420" required'+(' autofocus'if focus==index else''))
        +select_('akun_beban','Akun beban','akun_beban','Pilih akun beban')
        +input_('jumlah','Nominal isian setiap kejadian (Rp)'if show_tax else'Jumlah setiap kejadian (Rp)',settings=' inputmode="decimal" maxlength="16" required')
        +'</div><div class="form-grid biaya-item-meta">'
        +input_('tempo_hari','Jatuh tempo (hari dari tanggal kejadian terjadwal)','0',' type="number" min="0" step="1" required')
        +_input(prefix+'[tag]','Tag (pisahkan dengan koma)',', '.join(row.get('tag',[])),' maxlength="350"',scope=scope)
        +tax_controls
        +'</div><p class="muted">Tempo dihitung dari tanggal kejadian yang dijadwalkan, bukan tanggal Sistem memproses. Contoh: jadwal 31 Januari + 7 hari jatuh tempo 7 Februari, meskipun diproses 10 Februari.</p>'
        '<span hidden><input type="checkbox" data-item-custom></span>'
        '<p data-item-payment-note>Terutang · pembayaran dicatat terpisah</p>'
        +fixed+'<div class="biaya-item-actions">'+actions+'</div></fieldset>')


def render_editor(request,session,root,key,revision,values,choices=None,*,error='',preview='',q='',focus=None,number='',calendar_locked=False,allow_tax=False):
    loaded=choices is not None;choices=choices or{};rows=values.get('items')or[{}]
    existing_tax=any(row.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'for row in rows)
    tax_blocked=existing_tax and not allow_tax
    ready=loaded and not tax_blocked
    scope='ulang-loaded'if loaded else'ulang-shell'
    def input_(name,label,default='',settings=''):
        return _input(name,label,values.get(name,default),settings,scope=scope)
    ui=pembayaran_ui(None,[dict(row,mode_bayar='terutang')for row in rows])
    summary,marker,detail=preview.partition('<details>')
    fields=''.join(_row(i,row,choices,scope=scope,count=len(rows),focus=focus,allow_tax=allow_tax)for i,row in enumerate(rows,1))
    alert='<div role="alert" tabindex="-1" autofocus>'+escape(str(error))+'</div>'if error else''
    if tax_blocked:alert+='<p role="status">Pengaturan PPN jadwal ini tetap tersimpan. Penyuntingan sedang tidak tersedia; buka kembali setelah fitur PPN Biaya Berulang siap.</p>'
    tax_note=('<p>Bayar Nanti; pajak dapat dipilih per item. Versi pajak mengikuti tanggal kejadian terjadwal, bukan tanggal Sistem memproses.</p>'if allow_tax or existing_tax else'<p>Bayar Nanti tanpa PPN; pembayaran dicatat pada Biaya yang terbentuk. Jadwal berjalan sebagai Sistem perusahaan.</p>')
    without=('<label><input type="checkbox" name="tanpa_akhir" value="1"'
             +(' checked'if values.get('tanpa_akhir')=='1'else'')+'>Tanpa tanggal selesai</label>')
    ack=('<label><input type="checkbox" name="terapkan_tertunda" value="1"'
         +(' checked'if values.get('terapkan_tertunda')=='1'else'')
         +'>Saya memahami perubahan berlaku juga untuk kejadian tertunda yang belum terbentuk.</label>')
    editing=str(revision)!='0'
    if not editing:ack=''
    lock_note_id=scope+'-calendar-note'
    readonly=' readonly aria-describedby="'+lock_note_id+'"'if calendar_locked is True else''
    today=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat()
    start_settings=' type="date" required'+readonly+(' min="'+today+'"'if not editing and not calendar_locked else'')
    calendar_note=('<p id="'+lock_note_id+'" class="muted">Tanggal mulai dan interval tidak dapat diubah setelah Biaya pertama terbentuk. Nilai ini tetap dikirim untuk pemeriksaan server.</p>'if calendar_locked is True else '<p class="muted">Jadwal baru dimulai hari ini atau setelahnya; tanggal perusahaan diperiksa kembali saat menyimpan.</p>'if not editing else'')
    cancel=BASE+('/'+str(root)if editing else'')
    reference=input_('referensi','Referensi / keterangan jadwal'if allow_tax or existing_tax else'Nama / keterangan jadwal',settings=' maxlength="160"'+(' required'if existing_tax else''))
    if allow_tax or existing_tax:reference='<div>'+reference+'<p class="muted">Referensi wajib bila memakai PPN dan disalin ke setiap Biaya hasil. Referensi ini bukan nomor atau validasi Faktur Pajak.</p></div>'
    return (
        ui69.STYLES+ui69.tabs('berulang')
        +'<div class="biaya-editor-region"><style>.biaya-editor .biaya-form-fields{border:0;padding:0;margin:0;min-width:0}.biaya-editor.biaya-recurring-editor .biaya-item-main{grid-template-columns:repeat(2,minmax(0,1fr))}@media(max-width:760px){.biaya-editor.biaya-recurring-editor .biaya-item-main{grid-template-columns:minmax(0,1fr)}}</style>'
        +alert+'<p data-form-action-status role="status" aria-live="polite" hidden></p>'
        +tax_note
        +'<form class="biaya-editor biaya-recurring-editor" data-inline-actions="1" data-payable-only="1" data-fixed-payments="1"'+(' data-tax-master="1"'if allow_tax or existing_tax else'')+' method="post" action="'
        +BASE+'/'+escape(str(root),quote=True)+'">'
        +_hidden('csrf',request.cookies.get('lajur_csrf',''))+_hidden('company',session[1])
        +_hidden('request_key',key)+_hidden('revisi',revision)
        +_hidden('ui_pembayaran',json.dumps(ui,separators=(',',':')))
        +'<fieldset class="biaya-form-fields"'+(''if ready else' disabled')+'>'
        '<input type="checkbox" data-bayar-nanti checked disabled hidden>'
        '<button name="aksi" value="periksa" hidden formnovalidate tabindex="-1">Periksa isian</button>'
        '<div class="biaya-layout"><div><section class="panel"><h2>Jadwal biaya'
        +(' · '+escape(str(number))if number else'')+'</h2><div class="form-grid">'
        +reference
        +input_('mulai','Tanggal mulai',settings=start_settings)
        +input_('interval_bulan','Ulang setiap (bulan)','1',' type="number" min="1" max="120" step="1" required'+readonly)
        +input_('selesai','Tanggal selesai',settings=' type="date"')+without+'</div>'+calendar_note+ack
        +'</section><section class="panel" aria-label="Item Biaya Berulang">'+fields
        +('<button name="aksi" value="tambah" formnovalidate>Tambah item</button>'if len(rows)<MAX_ITEM else'')
        +'<p>Salin pilihan tidak menyalin nominal atau uraian.</p></section>'
        '<details class="panel biaya-contact-search"><summary>Cari penerima lain</summary>'
        +_input('q','Cari penerima',q,' type="search" maxlength="100"',scope=scope)
        +'<button name="aksi" value="cari" formnovalidate>Cari penerima</button></details></div>'
        '<aside class="panel biaya-summary" aria-label="Pratinjau jadwal"><h2>Sebelum menyimpan</h2>'
        '<p data-preview-status role="status" aria-live="polite">Lengkapi jadwal untuk melihat tiga tanggal berikutnya dan dampak biaya.</p>'
        '<template data-preview-placeholder><p>Jadwal dan nominal belum dihitung.</p></template>'
        '<div data-inline-preview>'+summary+'</div>'
        '<button type="button" class="secondary biaya-js-only" data-preview-retry hidden>Hitung lagi</button>'
        '<noscript><button name="aksi" value="periksa" formnovalidate>Periksa isian</button></noscript>'
        '<button name="aksi" value="simpan_jadwal" data-save-direct>Simpan jadwal</button>'
        '<a class="cancel" href="'+escape(cancel,quote=True)+'">Batal</a>'
        '<div data-inline-details>'+marker+detail+'</div>'
        '<p>Menyimpan jadwal tidak mencatat pembayaran. Setiap kejadian membentuk Biaya terutang tepat sekali.</p>'
        '</aside></div></fieldset></form>'+FORM_BEHAVIOR+'</div>')
