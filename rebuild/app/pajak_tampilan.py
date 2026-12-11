"""Read-only tax presentation. Never supplies a rate, account, amount or posting input."""
from decimal import Decimal, InvalidOperation, localcontext, ROUND_HALF_EVEN
from fractions import Fraction

def effective(rate,method,numerator,denominator):
    if rate is None or method not in ('umum','nilai_lain') or not numerator or not denominator:return 'Belum dapat dihitung'
    try:
        value=Fraction(Decimal(str(rate)))*Fraction(int(numerator),int(denominator))
        if not 0<=value<=100_000_000_000:return 'Periksa rincian'
        with localcontext()as ctx:
            ctx.prec=60;ctx.rounding=ROUND_HALF_EVEN
            number=Decimal(value.numerator)/Decimal(value.denominator)
            shown=number.quantize(Decimal('0.000001'))
            exact=Fraction(shown)==value
        label=format(shown,'f').rstrip('0').rstrip('.').replace('.',',') or '0'
        return (''if exact else'≈')+label+'%'
    except (ValueError,TypeError,ZeroDivisionError,InvalidOperation,OverflowError):return 'Periksa rincian'

def purpose(direction):return {'jual':'Penjualan · PPN Keluaran','beli':'Pembelian · PPN Masukan'}[direction]

STYLE='''<style>.ppn .tax-number{font-variant-numeric:tabular-nums;white-space:nowrap}.ppn .tax-preview{padding:16px;border:1px solid var(--line,#dce4dd);border-radius:8px;margin:16px 0}.ppn .tax-preview strong{display:block;font-size:24px;font-weight:600}.ppn .tax-account-help{margin:12px 0}.ppn .tax-reference summary{font-weight:600}.ppn .tax-reference[open] summary{margin-bottom:12px}.ppn .tax-reference .form-grid{margin-bottom:12px}.ppn .tax-actions{display:flex;flex-wrap:wrap;gap:16px}.ppn .tax-scope{margin:8px 0 16px;max-width:76ch}@media(max-width:600px){.ppn .tax-actions>*{min-height:44px}.ppn .tax-preview{padding:12px}}</style>'''

SCRIPT=r'''<script>(()=>{
 for(const form of document.querySelectorAll('form[data-ppn-editor]')){
  if(form.dataset.taxBound)continue;form.dataset.taxBound='1';
  const get=name=>form.elements.namedItem(name),out=form.querySelector('[data-effective]'),note=form.querySelector('[data-tax-formula]'),account=form.querySelector('[data-account-label]');
  const read=()=>{
   const rate=get('tarif').value.trim().replace(',','.'),method=get('metode').value,n=get('pembilang').value.trim(),d=get('penyebut').value.trim(),kind=get('perlakuan').value;
   out.textContent='Lengkapi perhitungan';note.textContent='Persentase tampilan bukan nominal pajak transaksi. Pratinjau transaksi tetap memeriksa tanggal, bukti dan pembulatan.';
   if(!['terutang','nol'].includes(kind)){out.textContent=kind?'Tidak memakai persentase':'Pilih perlakuan PPN';}
   else if(['umum','nilai_lain'].includes(method)&&/^\d{1,3}(\.\d{1,6})?$/.test(rate)&&/^\d{1,10}$/.test(n)&&/^\d{1,10}$/.test(d)){
    const [whole,part='']=rate.split('.'),scale=10n**BigInt(part.length),rateN=BigInt(whole)*scale+BigInt(part||'0'),num=rateN*BigInt(n),den=scale*BigInt(d);
    if(rateN<=100n*scale&&(rateN===0n)===(kind==='nol')&&BigInt(n)>0n&&BigInt(d)>0n&&BigInt(n)<=1000000000n&&BigInt(d)<=1000000000n&&(method!=='umum'||(BigInt(n)===1n&&BigInt(d)===1n))){
     const scaled=num*1000000n,mod=scaled%den,rounded=scaled/den+(mod*2n>den||(mod*2n===den&&(scaled/den)%2n===1n)?1n:0n),wholeResult=rounded/1000000n,decimal=(rounded%1000000n).toString().padStart(6,'0').replace(/0+$/,'');
     out.textContent=(mod?'≈':'')+wholeResult+(decimal?','+decimal:'')+'%';note.textContent='Persentase dasar '+rate.replace('.',',')+'% × faktor DPP '+n+'/'+d+'. Tanda ≈ berarti tampilan enam desimal; rasio tersimpan tetap utuh.';
    }else{out.textContent='Periksa persentase dan faktor DPP';note.textContent='DPP umum memakai 1/1. Nilai lama tidak diganti saat pilihan berubah; periksa isian sesuai rujukan.';}
   }else if(method==='khusus')out.textContent='Referensi saja';
   const code=get('akun').value.trim(),entry=Array.from(form.querySelectorAll('datalist option')).find(n=>n.value===code);
   account.textContent=code?(entry?code+' · '+entry.textContent:'Kode akun akan diperiksa saat disimpan'):'Belum dipetakan. Akun PPN dan pilihan pencatatan diperiksa pada transaksi.';
  };
  form.addEventListener('input',read);form.addEventListener('change',event=>{
   // Only an explicit choice may fill the fixed 1/1 ratio already required by the canonical validator.
   if(event.target===get('metode')&&get('metode').value==='umum'&&!get('pembilang').value&&!get('penyebut').value&&!get('metode').disabled){get('pembilang').value='1';get('penyebut').value='1';}
   read();
  });
  form.addEventListener('invalid',event=>{const section=event.target.closest('details');if(section)section.open=true;},true);read();
 }
})();</script>'''
