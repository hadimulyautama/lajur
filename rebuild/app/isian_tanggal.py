"""Reusable human DMY input with optional native picker; no automatic submit."""
from datetime import date
from html import escape
import re
from .tampilan_tanggal import tanggal_tampil

def parse(value):
    if type(value) is not str:raise ValueError('Tanggal tidak sah.')
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',value):return date.fromisoformat(value)
    if re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}',value):
        day,month,year=map(int,value.split('-'));return date(year,month,day)
    raise ValueError('Gunakan tanggal-bulan-tahun (DD-MM-YYYY).')

STYLE="""<style>
.date-input-controls{position:relative;min-width:0}
.date-input-controls .date-human{padding:9px 48px 9px 9px;font-size:16px;font-variant-numeric:tabular-nums;min-width:0}
.date-input-controls .date-picker-button{position:absolute;right:1px;top:1px;width:44px;min-width:44px;min-height:44px;height:44px;padding:0;display:flex;align-items:center;justify-content:center;color:#245f47;background:transparent;border-left:1px solid #d8e3da;border-radius:0 8px 8px 0}
.date-input-controls .date-picker-button[hidden]{display:none}
.date-input-controls .date-native{position:absolute;width:1px;height:1px;min-height:0;opacity:0;pointer-events:none;right:0;top:0;padding:0;border:0}
</style>"""
SCRIPT=r"""<script>(()=>{
 const iso=value=>{const m=/^(\d{2})-(\d{2})-(\d{4})$/.exec(value);return m?`${m[3]}-${m[2]}-${m[1]}`:'';};
 const human=value=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(value);return m?`${m[3]}-${m[2]}-${m[1]}`:'';};
 document.querySelectorAll('[data-date-field]').forEach(field=>{
  if(field.dataset.dateBound)return;field.dataset.dateBound='1';
  const text=field.querySelector('[data-date-human]'),picker=field.querySelector('[data-date-native]'),button=field.querySelector('[data-date-button]');
  if(!text||!picker||!button||typeof picker.showPicker!=='function')return;
  button.hidden=false;
  button.addEventListener('click',()=>{picker.value=iso(text.value);try{picker.showPicker();}catch{button.hidden=true;text.focus();}});
  picker.addEventListener('change',()=>{text.value=human(picker.value);text.dispatchEvent(new Event('input',{bubbles:true}));text.dispatchEvent(new Event('change',{bubbles:true}));text.focus();});
 });
})();</script>"""


def field(name,label,value,*,prefix,help_id,error=None,autofocus=False):
    if not all(type(v) is str and re.fullmatch(r'[a-z][a-z0-9_-]{0,50}',v) for v in (name,prefix,help_id)):raise ValueError('Identitas isian tanggal tidak sah.')
    value=value.isoformat() if type(value) is date else str(value or '')
    try:parsed=parse(value);visible=tanggal_tampil(parsed);native=parsed.isoformat()
    except ValueError:visible=value;native=''
    ident=prefix+'-'+name;note_id=ident+'-error'
    described=help_id+(' '+note_id if error else '')
    attrs=' aria-describedby="'+described+'"'+(' aria-invalid="true"' if error else '')+(' autofocus' if autofocus else '')
    icon='<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>'
    note='<p class="lr-error" id="'+note_id+'">'+escape(str(error))+'</p>' if error else ''
    return ('<div data-date-field><label for="'+ident+'">'+escape(label)+'</label><div class="date-input-controls">'
        +'<input class="date-human" data-date-human id="'+ident+'" name="'+name+'" type="text" required maxlength="10" pattern="[0-9]{2}-[0-9]{2}-[0-9]{4}" placeholder="DD-MM-YYYY" autocomplete="off" value="'+escape(visible,quote=True)+'"'+attrs+'>'
        +'<button class="date-picker-button" data-date-button type="button" hidden aria-label="Pilih '+escape(label.lower(),quote=True)+'">'+icon+'</button>'
        +'<input class="date-native" data-date-native type="date" tabindex="-1" aria-hidden="true" value="'+native+'">'
        +'</div>'+note+'</div>')
