# Kontrak domain paket gabungan — review independen, belum diterapkan

Ini meneruskan audit existing, bukan petaKledo baru. Sumberakuntansi accounting_direct_return74, pajak tax_direct_return74, Finance terpisah finance_shared_core74. Hasil adalah rancangan internal untukdiuji, bukan buktiBeta atau kebijakanperusahaan sudahditerapkan. Semua angka contoh sintetis; tarif dan akun tidak dihardcode.

## Retur pengiriman belum ditagih

Pengiriman46/54 telah memposting pendapatan/piutangbelumditagih serta stok/HPP. Tagihan48 hanya reklasifikasi piutang. Retur aktual memakai tanggal penerimaan kembali, gudang, jumlah/kondisi dan snapshotpengirimanaktif; tidak membuatfaktur fiktif atau refund. Cakupan yangtertunggak+tertagih wajibatribusi eksplisit, tidak mengubahseluruhsumber.

Oracle: pengiriman30Nov10kg pendapatan200.000/HPP130.000;10Des4kg layakjual kembali. Drpengurangpendapatan80.000/CrARbelumditagih80.000;Drstok52.000/CrHPP52.000. Novembertetap, Desembermemuatretur; sisatagihmaks6kg/120.000 tanpa gerakanstockkedua. Retur tidakmenghapus riwayatpernahkirim atau menjanjikanpenggantian otomatis. Retry/raceinvoice harusmemakai kapasitas sumberdanlockyangsama. Kondisiyangtidakdidukung harusditahan, bukandinikahkanbiayanyadiam-diam.

PPNpengiriman54hanya tambahan di luar VATyangtimbuldariDP. Retur harusmenelusur totalVATsumber,coverageDPdanbuktikoreksipajak; sekadarmembalikjurnalpengiriman akan salah. DPbelumteralokasi tetaphutangDP sampai kejadianpenyelesaiansah; coverage tidakdilepas2kali.

## Retur aktual unit aset

Pilihidentitasunit/pengakuansumber dan tanggalaktual; simpan persetujuanpemasok,kreditaktual dan buktipajak. Snapshotbiaya,akumulasi,NBV,settlement,ordinalterikat commit. Identitas,jurnalperolehandanpenyusutanlama tetap. Stopjadwalefektiftanggalpelepasan, atomikdenganretur menggunakan acquisitionlockyangsamadenganworker63.

Oracle10Des: biaya100juta, entry20Okt/20Nov@1juta, akumulasi2juta/NBV98juta. Kreditpemasok98juta:Drkreditpemasok98+Drakumulasi2/Craset100. Tidakadaentry20Des; entrylamautuh. Jika kredit95juta,rugi3jutamemerlukan pemetaanakunsah, bukanmembalikbebansusut2juta. Refundaktual40juta hanyaDrkas40/Crkredit40; sisakredit55juta. AP/DP/pembayaranasal tidakdiubahotomatis. Retursetelahrefund/stoppermanenpunyadependensi, janganmenjanjikanrestartjadwal atau koreksitanpamodel.

## Satu rekaman pajak sumber

Simpancompany/jenisdokumen/root/versi/baris, relasiDP→invoice→retur/refund;N/V/G,dasar,versipajak,akun,perlakuanbuku; nomor/tanggalFPDP/pelunasan/pengganti/pembatalan/retur; tanggal kas,bisnis,dokumenpajakterpisah; statuseksternalditerangkanoperatorbesertabukti/aktor/waktu. Ini bukanapprovalDJP otomatis.

Dikreditkan/belumd ikreditkan fiskalberbeda dariakunrecoverable/capitalized. Waitingforamendment/cancellation tidakdianggapcancelled. SumberDJP: https://pajak.go.id/id/coretaxpedia/status-waiting-for-amendment-cancellation , https://www.pajak.go.id/id/coretaxpedia/faktur-pajak-uang-muka-dan-pelunasan , https://www.pajak.go.id/id/coretaxpedia/retur-barang . Hanya faktaeksternalyangdibutuhkan diverifikasi, bukanmengisi ulangtarifberdasarkanmasterbaru.

## Finance: budget kas dan carryingDP terpisah

UntukDP333=N300+VAT33, awalDrDP300+DrPM33/Crkas333. InvoiceN1000/V110/G1110dengancoverage33:Draset1000+DrPM77+DrDP33/CrAP1110. AlokasiDP333:DrAP333/CrDP333. HasilPM110,DP0,AP777. Ini mirrorkontrakSales54, telahdireviewFinanceuntukQA. Coveragepajak terjadi saat invoice, bukan menunggu alokasikas. Jangan memakai asumsi lama saldoDP_GL==cashbudget.

Invariant tanpa refundsebelumtaxcorrection: carryingDP+VATDPbelumtercakup/belumd ibatalkan=budgetkasDPtersisa. Sesudah invoicepenuh dan alokasikasbaru200:DPbuku133,VATsisa0,budget133,AP910; refund133tidakmembalikPMlagi. Invoiceparsial111(N100/V11),coverage11,alokasi111:DPbuku200,VATbelumtercakup22,budget222,AP0. PMtotal33terdiridari11invoice+22DPsisa.

Refundsupplier222setelahkoreksipajaksah:DrDP22/CrPM22,laluDrkas222/CrDP222. Jikakaslebihdulu:Drkas222/CrDP200+Crkewajibanpenyelesaianpajak22;ketikakoreksipajaksahDrpenampung22/CrPM22. Accountpenampungtidakditetapkanotomatis; chooserexisting dapatmemintapemetaan transaksi yangsah secarabersyarat. Jika tidaktersedia, tahanjelas,tanpatanggalpalsu.

CustomerDP333awalnyaDrkas333/CrDPliability300+CrVAToutput33. Taxcancel sahDroutputVAT33/CrDP33,lalucashrefundDrDP333/Crkas333. Jikacashlebihdulu diperlukanasetpenyelesaianpajakyangsah, kemudianDrVAToutput/Crasetpenampung saatkoreksisah. Kasrefunddankoreksipajakmerupakaneventtertaut,tanggaldanbudgetmasing-masingtetap; tidakboleh terjadi duaVATreversal.

LegacyDP65/70/71tetapmode tanpaPPN. TidakmerekonstruksinilaiVATlama daritarifsekarang. Versibaru memerlukankomponenG/N/V,coverageC,koreksiKimmutable danrekonsiliasi penuh; akunalokasikas/refundditentukanbudgetgross+komponen, bukancarrryingDPsaja. JikaDPsudahhabisdialokasikan, returbarang/aset memakai kreditpemasoktersendiri, bukanrefundDP.

## QA gabungan yang belum selesai

Full/partialinvoice, alokasiditunda/sebagian,refundsebelum/sesudahcoverage, keduaurutankas–pajak,dokumeneksternalpending/replaced/cancelled,periode,two tenants,retry/concurrency,rollbackhalfwrite,rebuild/cutoff,jurnal/saldo/histori. UIaktualHP/desktop danjalanaplikasi wajib; skemaunitbukanpengganti. TidakadaCIpenuh,transaksinyata,integrasiPadiFlowataurilisparsial.
