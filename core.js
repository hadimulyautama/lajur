/* Isolated browser-session demo. No network or accounting ledger. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.LajurDemo = factory();
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const KEY = 'lajur-demo-drafts-v1';
  const companies = ['Demo Fiktif A', 'Demo Fiktif B'];
  const accounts = ['Kas Demo', 'Beban Demo'];
  function initial() {
    return {version: 1, next: 2, drafts: [{id:'D-0001',company:companies[0],date:'2026-01-15',
      description:'Contoh biaya operasional',lines:[{account:accounts[1],debit:'125000',credit:''},
        {account:accounts[0],debit:'',credit:'125000'}],archived:false,revision:1}]};
  }
  function copy(value) { return JSON.parse(JSON.stringify(value)); }
  function open(storage) {
    let state;
    const saved=storage.getItem(KEY);
    if (saved===null) { state=initial(); storage.setItem(KEY,JSON.stringify(state)); }
    else { state=JSON.parse(saved); if (!state || state.version!==1 || !Array.isArray(state.drafts) || !Number.isSafeInteger(state.next)) throw Error('Data contoh tidak dapat dibaca.'); }
    function write(next) { storage.setItem(KEY,JSON.stringify(next)); state=next; }
    function find(id, company) {
      if (!companies.includes(company)) throw Error('Perusahaan contoh tidak tersedia.');
      const row=state.drafts.find(d=>d.id===id && d.company===company);
      if (!row) throw Error('Draf tidak ditemukan.');
      return row;
    }
    function valid(value) {
      if (!value || !companies.includes(value.company) || typeof value.date!=='string' || value.date.length>10 ||
          typeof value.description!=='string' || value.description.length>500 || !Array.isArray(value.lines) || value.lines.length!==2)
        throw Error('Periksa kembali isian draf.');
      value.lines.forEach(line=>{
        if (!accounts.includes(line.account) || !/^\d{0,12}$/.test(line.debit) || !/^\d{0,12}$/.test(line.credit))
          throw Error('Pilih akun dan isi angka rupiah tanpa tanda baca.');
      });
    }
    return {
      list(company) { if (!companies.includes(company)) throw Error('Perusahaan contoh tidak tersedia.'); return copy(state.drafts.filter(d=>d.company===company)); },
      get(id,company) { return copy(find(id,company)); },
      save(value,id,revision) {
        valid(value);const next=copy(state);let row;
        if (id) {
          const current=find(id,value.company);
          if (current.archived || current.revision!==revision) throw Error('Draf berubah. Muat ulang sebelum menyimpan.');
          row=next.drafts.find(d=>d.id===id && d.company===value.company);row.revision++;
        } else {
          if (next.next>999999) throw Error('Batas draf contoh tercapai.');
          row={id:'D-'+String(next.next++).padStart(4,'0'),company:value.company,revision:1,archived:false};next.drafts.push(row);
        }
        row.date=value.date;row.description=value.description;row.lines=copy(value.lines);write(next);return copy(row);
      },
      archive(id,company,revision) { const old=find(id,company);if(old.archived||old.revision!==revision)throw Error('Draf berubah. Muat ulang.');
        const next=copy(state),row=next.drafts.find(d=>d.id===id&&d.company===company);row.archived=true;row.revision++;write(next);return copy(row); },
      restore(id,company,revision) { const old=find(id,company);if(!old.archived||old.revision!==revision)throw Error('Draf berubah. Muat ulang.');
        const next=copy(state),row=next.drafts.find(d=>d.id===id&&d.company===company);row.archived=false;row.revision++;write(next);return copy(row); }
    };
  }
  return {open,companies,accounts};
}));
