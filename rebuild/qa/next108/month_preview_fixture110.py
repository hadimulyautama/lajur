"""Existing public Purchasing65 recipe only; no old test assertions/run."""
from uuid import uuid4
def purchase(ctx,amount,parent=None):
 from psycopg.types.json import Jsonb
 read,write,role,today,supplier=(ctx[n]for n in('read','write','role','today','supplier'))
 doc,item,unit,version,receipt,event,key=[uuid4()for _ in range(7)]
 raw=dict(pemasok=str(supplier),tanggal=str(today),berlaku_sampai='',nomor_pemasok='',termin='',referensi='Sumber uji bulanan '+str(doc),pesan='',item=[dict(id=str(item),produk='',nama='Pekerjaan uji bulanan',jenis='Peralatan',merek='',model='',spesifikasi='',deskripsi='',jumlah='1',satuan='unit',harga=f'{amount//100}.{amount%100:02d}')])
 if parent:raw['tujuan_perbaikan']=[dict(item_id=str(item),asset_id=str(parent),kind='kapitalisasi_sumber',policy_reference='Kebijakan buku sintetis eksplisit',ready_on=str(today))]
 write(role,"SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat','pembelian',%s,NULL,'')",(doc,version,uuid4(),Jsonb(raw)))
 received=dict(tanggal=str(today),tanggal_penguasaan=str(today),nomor_bukti='QA-'+str(doc),referensi='Bukti uji bulanan',penguasaan='terverifikasi',unit=[dict(id=str(unit),item=str(item),jumlah='1',serial='',lokasi='Lokasi uji')])
 write(role,"SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,0,'catat',%s)",(doc,receipt,uuid4(),Jsonb(received)))
 data=dict(tanggal=str(today),tanggal_tagihan=str(today),nomor_tagihan='INV-'+str(doc),penerimaan=str(receipt),scope_pajak='tanpa_ppn_biaya_bunga',biaya='0',bunga='0',akun_utang='2100',akun_dp='1420',item=[dict(id=str(item),harga=f'{amount//100}.{amount%100:02d}',akun_aset='1500')],bukti='Pengakuan uji '+str(event))
 snapshot=read(role,"SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.pratinjau_keuangan_pembelian65(%s,%s,'akui',%s,NULL)s)x",(doc,event,Jsonb(data)))
 write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',(doc,event,key,'akui',Jsonb(data),None,snapshot[1]))
 return dict(doc=doc,item=item,unit=unit,event=event)
