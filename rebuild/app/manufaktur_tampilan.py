"""Standalone standard manufacturing master form.

INTEGRATION CONTRACT:
- Import the helpers from this module as app.manufaktur_tampilan after root review.
- values: ordinary produk_web editor values plus formula_jumlah, formula_satuan,
  formula_catatan, bahan=[{produk,jumlah,satuan}], samping=[...],
  biaya=[{akun,nilai}], permintaan, revisi_formula.
- goods: [{value,label,base,units:[{code,label}]}]. Selected records must be
  included even outside the first bounded page. accounts accepts (code,label)
  or ordinary produk_web (code,name,category) tuples.
- recipe_fields(...) is trusted extra_content INSIDE the existing product form.
  The base editor keeps CSRF/company/product revision and the single Save/Batal.
- Append script() AFTER the complete base editor output; do not put it inside
  the extra fields (the base submit button may not yet exist there).
- New GET lookup response: {company:UUID,jenis:'barang'|'akun',items:[...],
  page:int,more:bool}; server rechecks auth/company before sending it.
- GET /manufaktur/hasil/{requestUUID} only checks the same actor's receipt.
- For unknown POST outcome, use uncertain_form with original successful
  controls. It locks the submitted body, retains the request and never creates
  a new key. Known validation errors use editable base editor values instead.
- No renderer fetches data, chooses a cost method, posts inventory, or journals.
- Recipe circular references are allowed. This form never expands production.

This is frontend implementation work, NOT independent QA or a release proof.
"""
from html import escape
import json


MAX_ROWS = 20


def text(value):
    return escape('' if value is None else str(value), quote=True)


def hidden(name, value):
    return '<input type="hidden" name="'+text(name)+'" value="'+text(value)+'">'


def json_data(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


STYLES = '''<style>
.mfg28{min-width:0}.mfg28 .panel{margin-bottom:20px}
.mfg28 .actions{display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin:18px 0}.mfg28 .actions a{display:inline-flex;align-items:center;min-height:44px;padding:8px 0}.mfg28 h2{margin-bottom:8px}
.mfg28 p{overflow-wrap:anywhere}.mfg28 .mfg-intro{padding:16px 18px;border-left:4px solid #557f65;background:#edf4ee;margin:0 0 20px}
.mfg28 .mfg-section-head{display:flex;align-items:start;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:10px}
.mfg28 .mfg-section-head>div{min-width:0;flex:1}.mfg28 .mfg-section-head p{margin:0;color:#50665a;font-size:14px}
.mfg28 .mfg-row{min-width:0;margin:14px 0;border:1px solid #c9d8cd;border-radius:12px;padding:14px 16px;background:#fbfdfb}
.mfg28 .mfg-row legend{font-weight:750;font-size:14px;color:#254b36;padding:0 7px}
.mfg28 .mfg-grid{display:grid;grid-template-columns:minmax(220px,2fr) repeat(2,minmax(130px,1fr));gap:12px;align-items:start}
.mfg28 .mfg-grid>*{min-width:0}.mfg28 .mfg-cost-grid{grid-template-columns:minmax(240px,2fr) minmax(180px,1fr)}
.mfg28 label{margin:0}.mfg28 input,.mfg28 select{font-size:16px}.mfg28 small{font-size:13px;color:#526457;display:block;overflow-wrap:anywhere;margin-top:6px}
.mfg28 .mfg-row-footer{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-top:10px}
.mfg28 .mfg-row-footer p{margin:0;flex:1;min-width:180px}.mfg28 .mfg-row-footer button{flex:none}
.mfg28 .mfg-search summary{cursor:pointer;min-height:44px;padding:10px 0;color:#245f47;font-weight:650}
.mfg28 .mfg-search-line{display:flex;gap:8px;align-items:end;flex-wrap:wrap}.mfg28 .mfg-search-line label{flex:1;min-width:140px}
.mfg28 .mfg-search-actions{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:8px 0}
.mfg28 .mfg-search-actions button{padding:8px 12px}.mfg28 [data-mfg-lookup-state]{margin:6px 0}
.mfg28 .mfg-plan{border:1px solid #aac2b1;border-radius:12px;background:#f1f7f2;padding:18px;margin:20px 0}
.mfg28 .mfg-plan dl{display:grid;grid-template-columns:minmax(150px,1fr) minmax(0,2fr);gap:8px 18px;margin:12px 0}
.mfg28 .mfg-plan dt{color:#50665a}.mfg28 .mfg-plan dd{font-weight:700;overflow-wrap:anywhere;margin:0}
.mfg28 .mfg-no-rows{color:#526457;font-size:14px;padding:8px 0;margin:0}
.mfg28 .mfg-reference{background:#eef2f7;border-left:3px solid #72879e;padding:10px 12px;color:#435568;font-size:14px}
.mfg28 .mfg-warning{background:#fff4df;border-left:4px solid #a16b13;padding:14px 16px}
.mfg28 .mfg-readonly-values{white-space:pre-wrap;overflow-wrap:anywhere;background:#f7f9f6;padding:14px;border-radius:10px}
.mfg28 details summary:focus-visible{outline:3px solid #28754e;outline-offset:3px}
.mfg28 [data-mfg-status]{padding:12px 0;color:#304f3e}
@media(max-width:1000px){.mfg28 .mfg-grid{grid-template-columns:minmax(0,1fr) minmax(130px,1fr)}.mfg28 .mfg-product-choice{grid-column:1/-1}}
@media(max-width:580px){.mfg28 .mfg-grid,.mfg28 .mfg-cost-grid{grid-template-columns:minmax(0,1fr)}.mfg28 .mfg-product-choice{grid-column:auto}.mfg28 .mfg-row{padding:12px}.mfg28 .mfg-plan{padding:15px}.mfg28 .mfg-plan dl{grid-template-columns:minmax(0,1fr);gap:3px}.mfg28 .mfg-plan dd{margin-bottom:8px}.mfg28 .mfg-section-head button{width:100%}.mfg28 .mfg-row-footer{align-items:start}.mfg28 .mfg-row-footer button{width:100%}}
</style>'''


def _choice_items(goods, ident):
    records = [dict(record) for record in goods]
    if ident and not any(str(r.get('value')) == str(ident) for r in records):
        records.insert(0, dict(value=str(ident), label='Produk hasil ini', base='', units=[]))
    return records


def _select(name, label, items, selected='', *, marker='', required=False):
    options = [('','Pilih '+label.lower()), *items]
    if selected and not any(str(value) == str(selected) for value, _ in options):
        options.insert(1, (selected, 'Pilihan sebelumnya — nama belum dimuat'))
    return ('<label>'+text(label)+'<select name="'+name+'" '+marker+(' required' if required else '')+'>'
        + ''.join('<option value="'+text(value)+'"'+(' selected' if str(value) == str(selected) else '')+'>'+text(title)+'</option>' for value,title in options)
        + '</select></label>')


def _search(kind):
    return ('<details class="mfg-search"><summary>Cari '+('barang' if kind=='barang' else 'akun produksi')+'</summary>'
        '<div class="mfg-search-line"><label>Nama atau kode<input type="search" data-mfg-query maxlength="160" autocomplete="off"></label>'
        '<button class="secondary" type="button" data-mfg-search>Cari</button></div>'
        '<div class="mfg-search-actions"><button class="secondary" type="button" data-mfg-prev disabled>Sebelumnya</button>'
        '<button class="secondary" type="button" data-mfg-next disabled>Berikutnya</button></div>'
        '<p class="note" data-mfg-lookup-state role="status">Pencarian tidak menyimpan formulir.</p>'
        '<noscript><p class="note">Gunakan pilihan yang tersedia. Buka kembali halaman untuk memuat pilihan lain; Batal tidak menyimpan.</p></noscript></details>')


def _unit_field(name, value, record, section, index, suffix):
    ident='mfg-'+section+'-'+str(index)+'-'+suffix+'-units'
    units=(record or {}).get('units', [])
    options=[]
    for unit in units:
        code=unit.get('code',unit.get('value',''))
        options.append('<option value="'+text(code)+'">'+text(unit.get('label',code))+'</option>')
    return ('<div><label>Satuan<input name="'+name+'" value="'+text(value)+'" list="'+ident+'" '
            'data-mfg-unit maxlength="24" autocomplete="off"></label><datalist id="'+ident+'" data-mfg-unit-options>'
            +''.join(options)+'</datalist><small data-mfg-unit-note>Gunakan satuan yang terdaftar untuk barang ini.</small></div>')


def _material_row(section, index, row, goods, suffix):
    prefix='bahan' if section=='bahan' else 'samping'
    label='Bahan' if section=='bahan' else 'Hasil samping'
    ident=row.get('produk','')
    selected=next((r for r in goods if str(r.get('value'))==str(ident)),None)
    return ('<fieldset class="mfg-row" data-mfg-row data-mfg-kind="barang"><legend>'+label+' '+str(index)+'</legend>'
        '<div class="mfg-grid"><div class="mfg-product-choice" data-mfg-picker data-mfg-kind="barang">'
        +_select(prefix+'_produk','Barang',((r['value'],r['label']) for r in goods),ident,marker='data-mfg-product')
        +'<small data-mfg-selected-name>'+text(selected['label'] if selected else 'Pilih barang dari katalog perusahaan ini.')+'</small>'+_search('barang')+'</div>'
        '<div><label>'+('Jumlah bahan rencana (opsional)' if section=='bahan' else 'Jumlah rencana (opsional)')
        +'<input name="'+prefix+'_jumlah" value="'+text(row.get('jumlah',''))+'" inputmode="decimal" maxlength="18" '
        'data-mfg-quantity autocomplete="off"></label><small>'
        +('Kosong berarti belum ditetapkan. Nol berarti bahan ini tidak dipakai pada rencana ini.' if section=='bahan' else 'Kosong berarti belum ditetapkan; bukan hasil nol.')+'</small></div>'
        +_unit_field(prefix+'_satuan',row.get('satuan',''),selected,section,index,suffix)+'</div>'
        '<div class="mfg-row-footer"><p class="note">'
        +('Produk hasil ini boleh menjadi bahan. Tidak ada produksi anak otomatis.' if section=='bahan' else 'Nama dan jumlah hasil samping dapat diatur sesuai produk.')
        +'</p><button class="secondary" type="button" data-mfg-remove>Hapus baris</button></div></fieldset>')


def _cost_row(index, row, accounts):
    items=[(r[0],str(r[0])+' · '+str(r[1])) for r in accounts]
    return ('<fieldset class="mfg-row" data-mfg-row data-mfg-kind="akun"><legend>Biaya produksi '+str(index)+'</legend>'
        '<div class="mfg-grid mfg-cost-grid"><div data-mfg-picker data-mfg-kind="akun">'
        +_select('biaya_akun','Akun produksi',items,row.get('akun',''),marker='data-mfg-account')
        +'<small data-mfg-selected-name>'+text(next((label for code,label in items if str(code)==str(row.get('akun',''))),'Pilih akun produksi yang sah.'))+'</small>'+_search('akun')+'</div>'
        '<div><label>Nilai biaya rencana (Rp)<input name="biaya_nilai" value="'+text(row.get('nilai',''))
        +'" inputmode="decimal" maxlength="18" data-mfg-cost autocomplete="off"></label>'
        '<small>Maksimal dua desimal, tanpa pemisah ribuan. Nilai 0 harus diisi secara eksplisit.</small></div></div>'
        '<div class="mfg-row-footer"><p class="note">Ini rencana formula; belum mencatat biaya, kas atau utang.</p>'
        '<button class="secondary" type="button" data-mfg-remove>Hapus baris</button></div></fieldset>')


def _section(kind, title, note, rows, template, empty):
    return ('<section class="panel" data-mfg-section="'+kind+'"><div class="mfg-section-head"><div><h2>'+title+'</h2><p>'+note+'</p></div>'
        '<button type="button" class="secondary" data-mfg-add>Tambah '+('bahan' if kind=='bahan' else 'hasil samping' if kind=='samping' else 'biaya produksi')+'</button></div>'
        '<div data-mfg-rows>'+''.join(rows)+'</div><p class="mfg-no-rows" data-mfg-empty'+(' hidden' if rows else '')+'>'+empty+'</p>'
        '<template data-mfg-template>'+template+'</template><small class="note" data-mfg-row-count role="status" aria-live="polite">0 dari '+str(MAX_ROWS)+' baris</small></section>')


def recipe_fields(values, goods=(), accounts=(), *, ident='', request_key='', revision=0, loading=False,
                  lookup_url='/manufaktur/pilihan',optional_reference=True):
    """Return only extra fields inside the common product form, never a nested form."""
    suffix='shell' if loading else 'form'
    reference_note=('Memuat ketentuan takaran rencana…' if optional_reference is None else 'Kosongkan jika hasil setiap proses berubah. Jumlah bahan dan hasil aktual diisi saat Konversi Produk.' if optional_reference else 'Dukungan takaran tanpa acuan sedang disiapkan. Jumlah hasil rencana masih diperlukan pada versi database ini.')
    quantity_note=('Ketentuan isian akan tampil setelah data siap.' if optional_reference is None else 'Boleh kosong. Jika diisi, gunakan jumlah positif; ini bukan hasil aktual.' if optional_reference else 'Takaran tanpa acuan sedang disiapkan. Versi ini masih memerlukan jumlah rencana positif.')
    records=_choice_items(goods,ident)
    materials=values.get('bahan') or [dict(produk='',jumlah='',satuan='')]
    byproducts=values.get('samping') or []
    costs=values.get('biaya') or []
    controls=(hidden('permintaan',values.get('permintaan',request_key))
              +hidden('revisi_formula',values.get('revisi_formula',revision)))
    sections=_section('bahan','Bahan / komponen','Tentukan barang dan satuannya. Takaran boleh kosong jika setiap proses berbeda; pemakaian aktual diisi saat konversi.',
        [_material_row('bahan',i,row,records,suffix) for i,row in enumerate(materials,1)],
        _material_row('bahan',0,{},records,suffix),'Tambahkan bahan atau komponen formula.')
    sections+=_section('samping','Hasil samping (opsional)','Tambahkan produk lain yang dihasilkan. Tidak ada jenis hasil yang ditentukan oleh sistem.',
        [_material_row('samping',i,row,records,suffix) for i,row in enumerate(byproducts,1)],
        _material_row('samping',0,{},records,suffix),'Belum ada hasil samping dalam formula ini.')
    sections+=_section('biaya','Biaya produksi (rencana)','Nilai ini hanya rencana; biaya aktual diisi dan diperiksa saat konversi.',
        [_cost_row(i,row,accounts) for i,row in enumerate(costs,1)],_cost_row(0,{},accounts),'Belum ada biaya produksi rencana yang ditambahkan.')
    return (STYLES+'<div class="mfg28" data-mfg-editor="1" data-loading="'+('1' if loading else '0')+'" '
        'data-mfg-root-product="'+text(ident)+'" data-mfg-lookup="'+text(lookup_url)+'">'+controls
        +'<p class="mfg-intro">Produk manufaktur mempunyai formula bahan dan hasil. Menyimpan master ini tidak mengubah stok, nilai persediaan, atau jurnal.</p>'
        '<section class="panel"><h2>Takaran rencana'+(' (opsional)' if optional_reference else '')+'</h2><p>'+reference_note+'</p><div class="form-grid">'
        '<div><label>Jumlah hasil utama rencana'+(' (opsional)' if optional_reference else '')+'<input name="formula_jumlah" value="'+text(values.get('formula_jumlah',''))
        +'" inputmode="decimal" maxlength="18"'+(' required' if optional_reference is False else '')+' data-mfg-basis-quantity></label><small>'+quantity_note+'</small></div>'
        '<div><label>Satuan hasil utama<input name="formula_satuan" value="'+text(values.get('formula_satuan',values.get('dasar','')))
        +'" list="produk-units-'+suffix+'" maxlength="24" required data-mfg-basis-unit></label><small>Gunakan satuan milik produk hasil utama.</small></div></div>'
        '<p class="note">Hasil utama adalah produk yang diisi pada bagian Identitas produk di atas. Komponen dapat dibeli, diambil dari stok, atau mempunyai formula sendiri.</p></section>'
        +sections+'<section class="panel"><h2>Keterangan formula</h2><label>Catatan (opsional)<input name="formula_catatan" value="'
        +text(values.get('formula_catatan',''))+'" maxlength="500"></label></section>'
        '<section class="mfg-plan" aria-labelledby="mfg-plan-'+suffix+'"><h2 id="mfg-plan-'+suffix+'">Sebelum menyimpan</h2>'
        '<dl><dt>Hasil utama rencana</dt><dd data-mfg-summary-basis>'+text(values.get('formula_jumlah') or 'Belum ditetapkan')+' '+text(values.get('formula_satuan',values.get('dasar','')))
        +'</dd><dt>Isi formula</dt><dd data-mfg-summary-rows>'+str(len(materials))+' bahan · '+str(len(byproducts))+' hasil samping · '+str(len(costs))+' biaya rencana</dd>'
        '<dt>Stok dan pembukuan</dt><dd>Tetap — master formula saja</dd><dt>Biaya bahan / HPP</dt><dd>Ditentukan saat konversi aktual</dd></dl>'
        '<p class="note">Jumlah berbeda barang atau satuan tidak dijumlahkan. Formula berulang tidak menjalankan produksi secara otomatis.</p>'
        '<p class="note" data-mfg-limit-state role="status"></p></section>'
        '<script type="application/json" data-mfg-goods>'+json_data(records)+'</script>'
        '<noscript><p class="note">Tanpa JavaScript, baris yang sudah tampil tetap dapat diisi dan disimpan. Gunakan satuan/kode yang sah; pencarian dan penambahan baris langsung memerlukan JavaScript.</p></noscript></div>')


SCRIPT = r'''<script>(()=>{
 for(const root of document.querySelectorAll('[data-mfg-editor="1"][data-loading="0"]')){
  if(root.dataset.bound)continue;
  const form=root.closest('form');if(!form)continue;root.dataset.bound='1';form.dataset.manufaktur='1';
  let submitting=false,captured=null,recovering=false,ordinal=0;
  const basisUnit=form.elements.namedItem('formula_satuan');let basisFollowsBase=!!basisUnit&&!basisUnit.value;
  const defaultGoods=JSON.parse(root.querySelector('[data-mfg-goods]')?.textContent||'[]');
  const goods=new Map(defaultGoods.map(r=>[String(r.value),r]));
  const sections=[...root.querySelectorAll('[data-mfg-section]')];
  const node=(tag,value,attrs={})=>{const el=document.createElement(tag);if(value!==undefined)el.textContent=value;for(const[k,v]of Object.entries(attrs))el.setAttribute(k,v);return el;};
  const currentCompany=()=>String(form.elements.namedItem('company')?.value||'');
  const rootProduct=()=>String(root.dataset.mfgRootProduct||'');
  function selfRecord(){
   const name=String(form.elements.namedItem('nama')?.value||'Produk hasil ini'),base=String(form.elements.namedItem('dasar')?.value||'');
   const units=base?[{code:base,label:base}]:[];
   for(const row of form.querySelectorAll('[data-ratios] .ratio')){
    const code=row.querySelector('[name=satuan_alt]')?.value||'';if(code&&!units.some(u=>u.code===code))units.push({code,label:code});
   }
   return {value:rootProduct(),label:name+' · Produk hasil ini',base,units};
  }
  function describe(picker,record){
   const note=picker.querySelector('[data-mfg-selected-name]');if(note)note.textContent=record?.label||'Pilih barang dari katalog perusahaan ini.';
  }
  function unitOptions(row,record,{fillEmpty=false}={}){
   const input=row.querySelector('[data-mfg-unit]'),list=row.querySelector('[data-mfg-unit-options]');if(!input||!list)return;
   list.replaceChildren(...(record?.units||[]).map(u=>node('option',u.label||u.code||u.value,{value:u.code||u.value||''})));
   if(fillEmpty&&!input.value&&record?.base)input.value=record.base;
   const codes=new Set((record?.units||[]).map(u=>String(u.code||u.value||'')));
   const note=row.querySelector('[data-mfg-unit-note]');
   if(note)note.textContent=input.value&&codes.size&&!codes.has(input.value)?'Satuan yang Anda isi dipertahankan. Periksa kesesuaiannya dengan barang ini.':'Gunakan satuan yang terdaftar untuk barang ini.';
  }
  function preserveSelected(select,items){
   const old=select.value,selected=select.selectedOptions[0];
   const list=[...items];
   if(rootProduct()&&!list.some(r=>String(r.value)===rootProduct())&&select.hasAttribute('data-mfg-product'))list.unshift(selfRecord());
   if(old&&!list.some(r=>String(r.value)===old))list.unshift({value:old,label:selected?.textContent||'Pilihan sebelumnya — nama belum dimuat'});
   select.replaceChildren(new Option(select.hasAttribute('data-mfg-product')?'Pilih barang':'Pilih akun produksi',''),...list.map(r=>new Option(r.label,String(r.value),false,String(r.value)===old)));
   select.value=old;
  }
  function bindPicker(picker){
   if(picker.dataset.bound)return;picker.dataset.bound='1';
   const select=picker.querySelector('select'),query=picker.querySelector('[data-mfg-query]'),state=picker.querySelector('[data-mfg-lookup-state]');
   if(!select)return;
   let page=1,ticket=0,controller;
   const kind=picker.dataset.mfgKind;
   function chosen(fillEmpty=false){const record=kind==='akun'?{label:select.value?select.selectedOptions[0]?.textContent:'Pilih akun produksi yang sah.'}:select.value===rootProduct()?selfRecord():goods.get(select.value);describe(picker,record);unitOptions(picker.closest('[data-mfg-row]'),record,{fillEmpty});updateSummary();}
   select.addEventListener('change',()=>chosen(true));chosen();
   async function lookup(next){
    const current=++ticket,company=currentCompany();controller?.abort();controller=new AbortController();
    state.textContent='Memuat pilihan…';
    const params=new URLSearchParams({jenis:kind,company,q:query?.value||'',page:String(next)});if(select.value)params.set('selected',select.value);
    try{
     const response=await fetch(root.dataset.mfgLookup+'?'+params,{credentials:'same-origin',cache:'no-store',signal:controller.signal});
     const data=await response.json();if(current!==ticket||submitting||currentCompany()!==company)return;
     if(!response.ok)throw new Error(typeof data.error==='string'?data.error:typeof data.detail==='string'?data.detail:'Pilihan belum dapat dimuat.');
     if(data.company!==company||data.jenis!==kind||!Array.isArray(data.items)||!Number.isInteger(data.page))throw new Error('Pilihan berubah. Buka kembali halaman untuk melanjutkan.');
     if(data.items.some(r=>typeof r.value!=='string'||typeof r.label!=='string'))throw new Error('Pilihan tidak lengkap. Coba lagi.');
     if(kind==='barang')for(const item of data.items)goods.set(item.value,item);
     preserveSelected(select,data.items);page=data.page;chosen();
     picker.querySelector('[data-mfg-prev]').disabled=page<=1;picker.querySelector('[data-mfg-next]').disabled=!data.more;
     state.textContent=data.items.length?'Pilihan dimuat. Isian lainnya tetap.':'Tidak ada pilihan yang cocok. Ubah pencarian.';
    }catch(error){if(current===ticket&&error.name!=='AbortError')state.textContent=error.message||'Pilihan belum dapat dimuat. Isian tetap.';}
   }
   picker.querySelector('[data-mfg-search]')?.addEventListener('click',()=>lookup(1));
   picker.querySelector('[data-mfg-prev]')?.addEventListener('click',()=>lookup(Math.max(1,page-1)));
   picker.querySelector('[data-mfg-next]')?.addEventListener('click',()=>lookup(page+1));
   query?.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();lookup(1);}});
  }
  function rows(section){return [...section.querySelector('[data-mfg-rows]').querySelectorAll(':scope > [data-mfg-row]')];}
  function updateSection(section){
   const found=rows(section),kind=section.dataset.mfgSection,label=kind==='bahan'?'Bahan':kind==='samping'?'Hasil samping':'Biaya produksi';
   found.forEach((row,i)=>{
    row.querySelector('legend').textContent=label+' '+(i+1);
    const list=row.querySelector('[data-mfg-unit-options]'),input=row.querySelector('[data-mfg-unit]');
    if(list&&input){if(!row.dataset.unitIdentity)row.dataset.unitIdentity=String(++ordinal);list.id='mfg-unit-dynamic-'+kind+'-'+row.dataset.unitIdentity;input.setAttribute('list',list.id);}
    row.querySelector('[data-mfg-remove]').disabled=kind==='bahan'&&found.length===1;
    row.querySelectorAll('[data-mfg-picker]').forEach(bindPicker);
   });
   section.querySelector('[data-mfg-add]').disabled=found.length>=20;
   section.querySelector('[data-mfg-row-count]').textContent=found.length+' dari 20 baris';
   section.querySelector('[data-mfg-empty]').hidden=found.length>0;
  }
  function updateSummary(){
   const quantity=form.elements.namedItem('formula_jumlah')?.value||'Belum ditetapkan',unit=form.elements.namedItem('formula_satuan')?.value||'satuan belum dipilih';
   root.querySelector('[data-mfg-summary-basis]').textContent=quantity+' '+unit;
   root.querySelector('[data-mfg-summary-rows]').textContent=sections.map(s=>rows(s).length+' '+(s.dataset.mfgSection==='bahan'?'bahan':s.dataset.mfgSection==='samping'?'hasil samping':'biaya rencana')).join(' · ');
  }
  for(const section of sections){
   section.addEventListener('click',event=>{
    const add=event.target.closest('[data-mfg-add]'),remove=event.target.closest('[data-mfg-remove]');
    if(add&&section.contains(add)&&!add.disabled){
     if(rows(section).length>=20)return;
     const fragment=section.querySelector('[data-mfg-template]').content.cloneNode(true);
     const row=fragment.querySelector('[data-mfg-row]');section.querySelector('[data-mfg-rows]').append(fragment);updateSection(section);updateSummary();row.querySelector('select,input,button')?.focus();
    }else if(remove&&section.contains(remove)&&!remove.disabled){
     const row=remove.closest('[data-mfg-row]'),next=row.nextElementSibling?.querySelector('select,input')||row.previousElementSibling?.querySelector('select,input')||section.querySelector('[data-mfg-add]');
     row.remove();updateSection(section);updateSummary();next.focus();
    }
   });updateSection(section);
  }
  form.addEventListener('lajur:product-units-changed',()=>{
   if(rootProduct())goods.set(rootProduct(),selfRecord());
   for(const select of root.querySelectorAll('[data-mfg-product]'))if(select.value===rootProduct())unitOptions(select.closest('[data-mfg-row]'),selfRecord());
  });
  form.addEventListener('input',event=>{
   if(event.target.matches('[data-mfg-query]'))return;
   if(event.target.name==='formula_satuan')basisFollowsBase=false;
   if(event.target.name==='dasar'&&basisFollowsBase&&basisUnit)basisUnit.value=event.target.value;
   if(event.target.name==='nama'||event.target.name==='dasar'||event.target.name==='satuan_alt'){
    if(rootProduct())goods.set(rootProduct(),selfRecord());
    for(const select of root.querySelectorAll('[data-mfg-product]')){
     const self=[...select.options].find(o=>o.value===rootProduct());if(self)self.textContent=selfRecord().label;
     if(select.value===rootProduct())unitOptions(select.closest('[data-mfg-row]'),selfRecord());
    }
   }
   updateSummary();
  });
  function freeze(entries,message){
   for(const control of form.querySelectorAll('input,select,textarea,button'))control.disabled=true;
   for(const link of form.querySelectorAll('a')){if(link.textContent.trim()==='Batal'||link.hasAttribute('data-mfg-cancel'))link.replaceWith(node('span',message,{role:'status'}));}
   let transport=form.querySelector('[data-mfg-transport]');if(!transport){transport=node('div',undefined,{'data-mfg-transport':'1'});form.append(transport);}transport.replaceChildren();
   for(const[name,value]of entries)transport.append(node('input',undefined,{type:'hidden',name,value}));
   let status=form.querySelector('[data-mfg-status]');if(!status){status=node('p',undefined,{role:'status','data-mfg-status':'1'});form.append(status);}status.textContent=message;
  }
  form.addEventListener('submit',event=>{
   if(submitting||(recovering&&!event.submitter?.hasAttribute('data-mfg-retry'))){event.preventDefault();return;}
   if(!recovering)captured=[...new FormData(form)].map(([k,v])=>[k,String(v)]);
   submitting=true;freeze(captured,'Penyimpanan sedang diproses…');
  });
  addEventListener('pageshow',event=>{
   if(!event.persisted||!captured)return;
   recovering=true;submitting=false;freeze(captured,'Formulir ini sudah dikirim. Periksa hasil sebelum membuat permintaan lain.');
   let recovery=form.querySelector('[data-mfg-recovery]');if(!recovery){
    recovery=node('div',undefined,{'data-mfg-recovery':'1',class:'actions'});
    const key=captured.find(([name])=>name==='permintaan')?.[1];
    if(key)recovery.append(node('a','Periksa hasil (tab baru)',{href:'/manufaktur/hasil/'+encodeURIComponent(key),target:'_blank',rel:'noopener'}));
    const retry=node('button','Coba simpan isian yang sama',{type:'submit','data-mfg-retry':'1'});recovery.append(retry);form.append(recovery);
    // Submit handler reuses captured entries; it never mints a request key.
   }
   const retry=recovery.querySelector('button');retry.disabled=false;retry.textContent='Coba simpan isian yang sama';
  });
  updateSummary();
 }
})();</script>'''


def script():
    """Append after the complete base editor. No mandatory preview request."""
    return SCRIPT



def submitted_summary(values):
    """Readable identity for an uncertain POST; never query or imply a new write."""
    counts=' · '.join(str(len(values.get(key,[])))+' '+label for key,label in (('bahan','bahan'),('samping','hasil samping'),('biaya','biaya rencana')))
    return ('<section class="panel mfg-plan"><h2>Isian yang sudah dikirim</h2><dl>'
        '<dt>Nama produk</dt><dd>'+text(values.get('nama',''))+'</dd>'
        '<dt>SKU</dt><dd>'+text(values.get('sku',''))+'</dd>'
        '<dt>Hasil utama rencana</dt><dd>'+text(values.get('formula_jumlah') or 'Belum ditetapkan')+' '+text(values.get('formula_satuan',''))+'</dd>'
        '<dt>Isi formula</dt><dd>'+text(counts)+'</dd></dl><p>Isian percobaan ulang tetap sama. Periksa hasil untuk memastikan versi yang tersimpan.</p></section>')


def uncertain_form(action, entries, request_key, *, summary_html=''):
    """Unknown outcome: retry only the exact original body; no editable fields."""
    return (STYLES+'<div class="mfg28"><section class="mfg-warning" role="alert"><h2>Periksa hasil penyimpanan</h2>'
        '<p>Hasil permintaan belum dapat dipastikan. Isian yang sudah dikirim dikunci agar percobaan ulang tetap memakai identitas dan isi yang sama.</p></section>'
        +summary_html+'<form method="post" action="'+text(action)+'" data-mfg-uncertain="1">'
        +''.join(hidden(k,v) for k,v in entries)
        +'<div class="actions"><a href="/manufaktur/hasil/'+text(request_key)+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a>'
        '<button type="submit">Coba simpan isian yang sama</button></div><p class="note">Meninggalkan halaman tidak membatalkan permintaan yang sudah dikirim.</p></form></div>'
        '<script>(()=>{for(const form of document.querySelectorAll("form[data-mfg-uncertain]")){if(form.dataset.bound)continue;form.dataset.bound="1";let sent=false;form.addEventListener("submit",event=>{if(sent){event.preventDefault();return;}sent=true;form.querySelector("button").disabled=true;form.querySelector("button").textContent="Memeriksa isian yang sama…";});addEventListener("pageshow",event=>{if(event.persisted){sent=false;form.querySelector("button").disabled=false;form.querySelector("button").textContent="Coba simpan isian yang sama";}});}})();</script>')
