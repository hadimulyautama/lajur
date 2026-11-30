"""Transient profit scenarios, isolated from financial forms and posting authority."""
from uuid import uuid4
from .persediaan_forms import json_data

# Integer minor currency and six-place quantities; shared by browser and oracle tests.
CALCULATOR=r'''
const scale=1000000n;
function decimal(value,places){
 if(typeof value==='number'&&!Number.isSafeInteger(value))return null;
 const text=String(value??'').trim(),m=/^(\d{1,18})(?:[.,](\d+))?$/.exec(text);
 if(!m||(m[2]||'').length>places)return null;
 return BigInt(m[1])*10n**BigInt(places)+BigInt((m[2]||'').padEnd(places,'0')||'0');
}
function rounded(n,d){if(d<=0n)return null;return n<0n?-((-n+d/2n)/d):(n+d/2n)/d;}
function calculate({total,outputs,prices,sellingEnabled=false,selling=''}){
 const cost=decimal(total,0);let known=0n,complete=true,side=0n;
 const lines=outputs.map((o,i)=>{
  const qty=decimal(o.quantity,6),price=decimal(prices[i],2);
  const revenue=qty===0n?0n:qty===null||price===null?null:rounded(qty*price,scale);
  if(revenue===null)complete=false;else {known+=revenue;if(i>0)side+=revenue;}
  return {qty,price,revenue};
 });
 const revenue=complete?known:null,profit=revenue===null||cost===null?null:revenue-cost;
 const extra=sellingEnabled?decimal(selling,2):0n;
 const contribution=profit===null||extra===null?null:profit-extra;
 const main=lines[0]?.qty;
 const breakeven=cost===null||lines.slice(1).some(l=>l.revenue===null)||extra===null||main===null||!main?null:rounded((cost+extra-side)*scale,main);
 return {cost,known,revenue,profit,extra,contribution,breakeven,margin:profit===null||!revenue?null:rounded(profit*10000n,revenue),lines};
}
function money(v){if(v===null)return 'Belum dapat dihitung';const sign=v<0n?'−':'';if(v<0n)v=-v;return sign+'Rp '+(v/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.')+(v%100n?','+(v%100n).toString().padStart(2,'0'):'');}
'''

CLIENT=r'''
const panel=document.currentScript.previousElementSibling;
if(!panel?.matches('[data-profit-simulator]'))return;
const financial=panel.parentElement.querySelector('form[data-loading]');
if(!financial||financial.dataset.uncertain==='1')return;
const node=(tag,text,attrs={})=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);return e;};
let quote=null,outputs=[],announceTimer;
const prices=new Map(),rows=panel.querySelector('[data-profit-rows]'),status=panel.querySelector('[data-profit-status]'),metrics=panel.querySelector('[data-profit-metrics]'),live=panel.querySelector('[data-profit-live]'),extra=panel.querySelector('[data-profit-selling]'),include=panel.querySelector('[data-profit-include]');
const method=m=>({FIFO:'FIFO',AVERAGE:'Rata-rata bergerak'}[m]||m);
function invalidate(){quote=null;outputs=[];rows.replaceChildren();metrics.replaceChildren();status.textContent='Lengkapi dampak konversi untuk menyiapkan simulasi. Angka sebelumnya belum berlaku.';live.textContent='';clearTimeout(announceTimer);}
function metric(label,value){const attrs=/^Perkiraan (pendapatan|laba|rugi)|^Margin kotor/.test(label)?{class:'profit-primary'}:{};metrics.append(node('dt',label,attrs),node('dd',value,attrs));}
function update(){
 extra.disabled=!include.checked;if(!include.checked){extra.setAttribute('aria-invalid','false');panel.querySelector('[data-profit-selling-note]').textContent='Biaya jual hanya untuk skenario; tidak dibukukan sebagai biaya. Kontribusi bukan laba bersih.';}
 if(!quote)return;
 const entries=[...rows.querySelectorAll('[data-profit-price]')];
 const result=calculate({total:quote.total_hasil,outputs,prices:entries.map(e=>e.value),sellingEnabled:include.checked,selling:extra.value});
 entries.forEach((input,i)=>{
  const line=result.lines[i];if(line.qty!==0n)prices.set(outputs[i].key,input.value);const bad=line.qty!==0n&&input.value.trim()!==''&&line.price===null;
  input.setAttribute('aria-invalid',String(bad));input.closest('[data-profit-row]').querySelector('[data-profit-revenue]').textContent=bad?'Harga tidak sah — gunakan angka tanpa pemisah ribuan, maksimal 2 desimal.':line.qty===0n?'Tidak dihasilkan':line.revenue===null?'Harga belum ditetapkan':money(line.revenue);
 });
 extra.disabled=!include.checked;const badExtra=include.checked&&extra.value.trim()!==''&&result.extra===null;extra.setAttribute('aria-invalid',String(badExtra));panel.querySelector('[data-profit-selling-note]').textContent=badExtra?'Biaya jual tidak sah — gunakan angka tanpa pemisah ribuan, maksimal 2 desimal.':include.checked&&result.extra===null?'Biaya jual belum ditetapkan. Kontribusi dan impas belum lengkap.':'Biaya jual hanya untuk skenario; tidak dibukukan sebagai biaya. Kontribusi bukan laba bersih.';
 metrics.replaceChildren();metric('Biaya proses dari pratinjau',money(result.cost));metric('Perkiraan pendapatan seluruh hasil',result.revenue===null?'Belum lengkap; subtotal diketahui '+money(result.known):money(result.revenue));
 metric(result.profit!==null&&result.profit<0n?'Perkiraan rugi kotor proses':'Perkiraan laba kotor proses',money(result.profit));
 let margin='Belum dapat dihitung';if(result.revenue===0n)margin='Tidak tersedia — pendapatan nol';else if(result.margin!==null){const n=result.margin<0n?-result.margin:result.margin;margin=(result.margin<0n?'−':'')+(n/100n)+','+(n%100n).toString().padStart(2,'0')+'%';}metric('Margin kotor terhadap pendapatan',margin);
 if(include.checked)metric('Kontribusi setelah biaya jual yang dipilih',money(result.contribution));
 metric('Perkiraan harga impas hasil utama per '+outputs[0].unit+(include.checked?' termasuk biaya jual':' sebelum biaya jual'),result.breakeven===null?'Belum dapat dihitung':'Sekitar '+money(result.breakeven));panel.querySelector('[data-profit-bep-note]').textContent=result.breakeven!==null&&result.breakeven<0n?'Perkiraan pendapatan hasil samping sudah menutup biaya proses dan biaya jual yang dipilih. Angka impas negatif bukan saran harga jual negatif.':'Impas dibulatkan ke dua desimal; ini perkiraan, bukan batas minimum harga jual yang menjamin tidak rugi.';
 clearTimeout(announceTimer);announceTimer=setTimeout(()=>{live.textContent=result.profit===null?'Perkiraan laba belum dapat dihitung.':(result.profit<0n?'Perkiraan rugi kotor ':'Perkiraan laba kotor ')+money(result.profit)+'.';},300);
}
function accept(data){
 const s=data?.snapshot;
 if(!s||s.partial||!s.hasil||!(/^[0-9a-f]{64}$/).test(data.fingerprint||'')){invalidate();return;}
 quote=s;const source=[s.hasil,...(s.hasil_samping||[])];
 outputs=source.map(o=>({key:JSON.stringify([financial.elements.namedItem('company').value,o.produk,o.dasar]),quantity:o.jumlah_dasar,unit:o.dasar,sku:o.sku,name:o.nama}));
 rows.replaceChildren();outputs.forEach((o,i)=>{
  const id=panel.id+'-price-'+i,input=node('input',undefined,{id,type:'text',inputmode:'decimal',maxlength:'21','data-profit-price':'','aria-describedby':id+'-note'});input.value=prices.get(o.key)||'';if(decimal(o.quantity,6)===0n){input.value='';input.disabled=true;input.setAttribute('aria-describedby',id+'-note');}
  const card=node('div',undefined,{'data-profit-row':'',class:'profit-output'});
  card.append(node('h3',(i?'Hasil samping':'Hasil utama')+' · '+o.sku+' · '+o.name),node('p',String(o.quantity).replace('.',',')+' '+o.unit+' · satuan dasar persediaan'),node('label','Perkiraan harga jual (Rp per '+o.unit+')',{for:id}),input,node('p',decimal(o.quantity,6)===0n?'Harga tidak diperlukan karena hasil tidak dihasilkan.':'Tanpa pemisah ribuan; koma atau titik untuk desimal.',{id:id+'-note',class:'note'}),node('p','',{'data-profit-revenue':'',class:'profit-revenue'}));rows.append(card);
 });
 status.textContent='Menggunakan biaya dari pratinjau terbaru · '+method(s.metode)+' · gudang '+(s.gudang?.kode||'')+'. Harga jual hanya perkiraan, bukan alokasi nilai persediaan. Periksa harga skenario setiap kali jumlah atau produk berubah.';
 update();
}
financial.addEventListener('lajur:conversion-quote',event=>accept(event.detail));
financial.addEventListener('lajur:conversion-invalid',invalidate);
financial.addEventListener('submit',invalidate);
addEventListener('pageshow',event=>{if(event.persisted)invalidate();});
panel.addEventListener('input',update);
panel.addEventListener('keydown',event=>{if(event.key==='Enter'&&event.target.matches('input')){event.preventDefault();update();}});
panel.querySelector('[data-profit-reset]').addEventListener('click',()=>{prices.clear();for(const input of rows.querySelectorAll('input'))input.value='';include.checked=false;extra.value='';update();});
panel.querySelector('[data-profit-back]').addEventListener('click',()=>{const target=['[data-retry]','[data-save]','[data-preview]'].map(s=>financial.querySelector(s)).find(e=>e&&!e.disabled);if(target){target.focus();return;}const note=financial.querySelector('[data-engine-submitted-status]');if(note){note.setAttribute('tabindex','-1');note.focus();}});
const open=financial.querySelector('[data-open-simulation]');if(open){open.hidden=false;open.addEventListener('click',()=>{panel.open=true;panel.querySelector('summary').focus();panel.scrollIntoView({block:'nearest'});});}
const initial=JSON.parse(panel.querySelector('[data-profit-initial]').textContent);if(initial.snapshot)accept(initial);else invalidate();
'''

STYLE='''<style>
.profit-simulator{margin-top:24px;padding:18px;border:1px solid #bdc7d2;border-radius:12px;background:#f7f9fc;overflow-wrap:anywhere}.profit-simulator summary{font-weight:700;min-height:44px;cursor:pointer}.profit-simulator .profit-outputs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.profit-simulator .profit-output{min-width:0;padding:16px;border:1px solid #ccd4dd;border-radius:10px;background:white}.profit-simulator input{max-width:100%;box-sizing:border-box}.profit-simulator label{display:block}.profit-simulator .profit-include{display:flex;align-items:center;gap:10px;min-height:44px}.profit-simulator .profit-include input{width:auto;min-width:20px;min-height:20px}.profit-simulator .profit-metrics{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:8px 16px}.profit-simulator .profit-metrics dt,.profit-simulator .profit-metrics dd{margin:0;padding:8px 0}.profit-simulator .profit-metrics dd{font-weight:500}.profit-simulator .profit-metrics .profit-primary{font-weight:700}.profit-simulator .profit-metrics dd.profit-primary{font-size:1.15rem}.profit-simulator [aria-invalid="true"]{border:2px solid #a62c31}.profit-simulator .profit-revenue{font-weight:600}
@media(max-width:700px){.profit-simulator .profit-outputs,.profit-simulator .profit-metrics{grid-template-columns:minmax(0,1fr)}.profit-simulator .profit-metrics dt{padding-bottom:0}.profit-simulator .profit-metrics dd{padding-top:0;margin-bottom:12px}}
</style>'''


def panel(snapshot=None,fingerprint=''):
    initial=json_data(dict(snapshot=snapshot,fingerprint=fingerprint))
    # Streamed pages retain a hidden scaffold; every render needs distinct DOM IDs.
    prefix='profit-'+uuid4().hex
    template=STYLE+'''<details id="__PROFIT_PANEL_ID__" class="profit-simulator" data-profit-simulator><summary>Simulasi keuntungan — opsional</summary><p>Simulasi sementara di halaman ini; tidak disimpan bersama konversi dan tidak mengubah stok atau jurnal. Perkiraan laba kotor = pendapatan seluruh hasil − biaya proses. Nilai alokasi hasil samping bukan harga jual.</p><p data-profit-status></p><div class="profit-outputs" data-profit-rows></div><label class="profit-include"><input type="checkbox" data-profit-include>Sertakan biaya jual dalam simulasi</label><label for="__PROFIT_PANEL_ID__-selling">Biaya jual skenario (Rp total)</label><input id="__PROFIT_PANEL_ID__-selling" type="text" inputmode="decimal" maxlength="21" data-profit-selling aria-describedby="__PROFIT_PANEL_ID__-selling-note" disabled><p class="note" id="__PROFIT_PANEL_ID__-selling-note" data-profit-selling-note>Biaya jual hanya untuk skenario; tidak dibukukan sebagai biaya. Kontribusi bukan laba bersih.</p><dl class="profit-metrics" data-profit-metrics></dl><p class="note" data-profit-bep-note></p><p>Harga impas proses memperhitungkan perkiraan pendapatan hasil samping; berbeda dari biaya persediaan utama per satuan. Hasil belum mencakup pajak atau biaya yang tidak dimasukkan.</p><p data-profit-live role="status" aria-live="polite" aria-atomic="true"></p><div class="actions"><button type="button" class="secondary" data-profit-reset>Kosongkan skenario</button><button type="button" class="secondary" data-profit-back>Kembali ke tindakan konversi</button></div><noscript><p>Simulasi memerlukan JavaScript. Konversi tetap dapat dihitung dan disimpan melalui formulir di atas.</p></noscript><script type="application/json" data-profit-initial>'''
    return template.replace('__PROFIT_PANEL_ID__',prefix)+initial+'</script></details><script>(()=>{'+CALCULATOR+'\n'+CLIENT+'\n})();</script>'
