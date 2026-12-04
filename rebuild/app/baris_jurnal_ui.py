"""Shared line controls; modules keep their own posting and schedule rules."""
from html import escape
def e(value):return escape(str(value),quote=True)
def controls(rows,accounts):
    options=''.join('<option value="'+e(c)+'">'+e(c+' — '+n)+'</option>' for c,n,active in accounts if active)
    body=''
    body+='<datalist id="journal-accounts">'+options+'</datalist><div data-journal-lines>'
    for i,r in enumerate(rows):
        body+='<fieldset class="journal-line"><legend>Baris '+str(i+1)+'</legend><div class="journal-fields">'
        for name,label,limit in [('akun','Akun',200),('deskripsi','Deskripsi',500),('debit','Debit',16),('kredit','Kredit',16)]:
            body+='<label>'+label+'<input name="'+name+'" maxlength="'+str(limit)+'" value="'+e(r[name])+'"'+(' list="journal-accounts" required autocomplete="off"' if name=='akun' else ' inputmode="decimal"' if name in ('debit','kredit') else '')+'></label>'
        body+='</div><p><button class="secondary" name="aksi" value="hapusbaris:'+str(i)+'" data-remove formnovalidate'+(' disabled' if len(rows)<=2 else '')+'>Hapus baris</button></p></fieldset>'
    body+='</div><button class="secondary" name="aksi" value="tambah" data-add formnovalidate'+(' disabled' if len(rows)>=50 else '')+'>Tambah baris</button>'
    return body
