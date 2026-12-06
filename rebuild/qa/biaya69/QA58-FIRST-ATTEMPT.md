# QA58A aktual — P1 preview422 sebelum Savejadwal

Root menyerahkan actualapp58A manifest`8025d3bd44ce589a75b0a3e0884ea216ef68a47730e2e855b997c4e2dde5fcda`, factory`app69_factory_58a.py`, schema58COMMIT142tabel/registry55 serta preflightI/A/B+async+health. QA hanya menjalankan manusiaA1366light; seluruhworker0, belumSystemprovision/tick.

Receipt `lajur-biaya69-runtime/qa69/schedule58a-a1366-0f08950fb147/` mempertahankan `report.json`, `flow/baseline.json`, `flow/steps.json`, `failure.png` dan `readback-after-preview422.json`.

Langkah:

1. Login/CSRF asli→pilihperusahaanA→Biaya→tabBiayaBerulang.
2. Tambahjadwal→Batal: **PASS no-write**.
3. Tambahjadwalbaru, Tambahitem(readonlyPOST200). MulaihariDBAsia/Jakarta`2026-12-07`, interval1bulan, akhir`2027-02-07`; dua itemRp111.000, akun5600/5500, supplierexisting, tempo14/30hari dan tagkantor1/2.
4. Pratinjau mengembalikan422; UI menampilkan **“Perusahaan tidak sesuai. Buka kembali Biaya sebelum melanjutkan.”**, Simpanjadwal disabled. Tidak ada Savejadwal diklik.

**P1 seamtransport terkonfirmasi secara source dan gejala aktual:** shared `dokumen_biaya_interaksi.FORM_BEHAVIOR` membentuk bodypreview lalu menghapus `ui_pembayaran`; `biaya_berulang58_form.read_body` justru mewajibkannya. `live_preview` memanggilbodyparser yang gagal sebelum masuk `preview_form` dan sebelum envelope `{company,state,message,html}`. Genericclient membacaresponse422 tanpa `company` dan menampilkan pesancompanymismatch yang tidak sesuai. Bukan bukti akses tenant berubah. Root diminta memperbaiki kontrakpreview tanpa menghilangkan validasi writeidentity/CSRF/company. QA tidak mengedit immutablecopy/app/ACL.

18/18HTTP matched, no proxy/page errors. Rootformbelumtersimpan`1c826ce8-6cd5-45b9-ac16-9797db79d779`; readbackcount0. Wholebusinessdigest before/after persis`fd86f46fcac346d0e14a00bc9fc7e6aaede62593e85d5aa6832ad16f81fad7c6`; FIRST57 latest`212131ce-e6e9-4e79-886e-7dc1e6840935`, item/anchor/ledger/jurnal tetap identik. Seluruh80koneksi aplikasi/browser/proxy ditutup; ACKwriterfreeze diberikanroot. Tidak mengulangPOST/seed/reset atau menjalankanSystem.

Create/edit/statusjadwal belumdijalankan; filterUIgap sudahdilaporkan terpisah. Screenshotexisting dibagikan keUIreviewer untuk inspek-sibaca-saja; tidak membuat viewport/dark baru saatP1tertahan. BukanGO58/69.

## Percobaan58B — seam parser tertutup, P1 transformasi item ditemukan

Root menyediakan factory58B dengan autentikasi Sistem resmi yang terpisah dan preflight TLS/publicdue/identity/IAB/async/health PASS; appworker tetap0. Immutablemanifest58B`6c351792262f9fcd4f9924d05afaafa9b588d5c5aa74c540b6afe2e8ad4e66b3`. Baseline QA diambil **sesudah** provision Sistem resmi, bukan dibandingkan digest pra-provision. Tidak memakai rolefallback/SETROLE/privatekonteks; tick belum tercapai.

Receipt `qa69/schedule58b-a1366-c6fd4e200599`: login asli→tabBiayaBerulang→Tambah/Batal PASSno-write; intentroot`1c826ce8-6cd5-45b9-ac16-9797db79d779` diperiksa absent dan digunakan kembali sebagai formbelumtersimpan, bukan Saveulang. Dua item dan kalender sama seperti di atas. Actualpreview422 kini menampilkan pesan validasi yang benar **“Item1:Kolom item tidak lengkap atau tidak dikenali.”**; pesancompanymismatch58A sudah tidak muncul.

P1 baru pada seamtransformasi: `biaya_berulang58_web.calculate()` mengirim `dict(item,...)` ke `dokumen_biaya_preview.hitung`, sehingga fieldkhususjadwal`tempo_hari` ikut masuk ordinaryitem validator strict. Fielditu seharusnya dipakai untuk menghitung `jatuh_tempo`, lalu dibuang dari ordinaryrow, seperti SQL `_isian_biaya_berulang58()` yang sudah membentuk fieldset ordinary secara eksplisit. Jangan melonggarkan validator ordinary untuk mengakomodasinya. Sourcefrozen58B tidak diubah QA.

18/18HTTP, no page/proxy error;109koneksi aplikasi/browser/proxy ditutup. Readbackseluruhfakta/FIRST57 before=afterdigest`48bb210a751f6694e0fc6fb366d251e39cee6941f27c87b84a3577c8c7cc192a`, jadwalcount0, `system_phase_started=false`. Tidak ada Savejadwal/tick/replay. Root menerima P1 dan ACKfreeze; UIreviewer hanya menerima screenshotexisting (perbaikan checkbox/2×2 tampak), tidak membuat ulangdemiinspeksi.

RunnercontrollerSistem sudah disiapkan tetapi **belum dijalankan**: setelah humanphase aktifversi4, satu actualrunner.tick scoped flag1 (tanpadaemon), validasi GL/auditSystem/link asal, exactsuccesskeyreplay dan keybaru ordinalsama harus conflictno-write, lalu Hapusjadwal viaUI menjagaBiayahasil. Eksekusi menunggu perbaikan source/handoff berikut; tidak ada klaim PASS Sistem atau rilis69.

## Penutupan58C — human/System/Hapus jadwal lulus, scope desktop terang

Root memperbaiki satu file transformasi item preview, tanpa melonggarkan ordinaryvalidator atau menggantiSQL/auth. Manifest58C`6d53874e2f5be235c14ffd5f19e0abdfdb9cb69cc967705b5b1538c48804d025`; diffindependen58B→58C hanya`biaya_berulang58_web.py`. DuaP1 preview sebelumnya tertutup melalui entry aktual; frozen copy/receipt sebelumnya utuh.

Bukti berantai yang mempertahankan setiap commit dan tidak mengulang write:

- `qa69/schedule58c-a1366-62e1c2361154`: human create/modify/Jeda/Lanjut PASS,41HTTP. JadwalBB-2026-1, root`1c826ce8-6cd5-45b9-ac16-9797db79d779`, versi4aktif; semuafakta lama/GL tetap sebelumtick. FilterUIbaru q/status, Batal, label dan layout1366 PASS.
- `qa69/resume-system58c-a1366-f3724fdfe565`: satu actual`runner.tick` selected1/committed1; canonicalevent`16fd5e82-9f63-413d-8e1f-9449216c305b`. StopadapterOID kemudian diperiksa readonly: actor/principal benar, OIDJSONstring sama dengan bindinginteger. Tick tidak diulang.
- `qa69/finish58c-a1366-4c4ecd603ce2/flow/system/report.json`: auditSistem/GL/relasiasal/faktaB/stokkanonis/originaljournalhash PASS. Successkeyreplay same receipt/no-write; parentbaru ordinal1 ditolakP0003/no-write. Perhentian selectorBY yang ikutmatch LJ-BY adalah harness saja; bukti hijau ini tidak diulang saat menyelesaikanUI.
- `qa69/ui-finish58c-a1366-b231097c241f`: GEThasil melalui linkBYnyata→detail mencantumkan Sistem/jadwalasal; kembali→CancelHapus no-write→Hapusjadwal303 versi5/dihentikan.16/16HTTP, proxyclosed,117koneksi aplikasi/browser tertutup. ACKfreeze kepada root sebelum operator backup/restore.

Oracle: itemA setelah editRp121.000/akun5600 + B Rp111.000/5500, totalRp232.000. BiayaSistem`43105c95-d230-67ad-e4af-60114976cc47` nomorBY-2026-4, jurnal`9dbd8b38-22bd-438a-afad-6e5d0add7b82`, date07-12-2026. Dr5600=12.100.000sen,Dr5500=11.100.000sen,Cr2100=23.200.000sen; tidak mengubahkas/PPN/stok/HPP. Snapshotversi4 menyimpan manusia pembuatversi berbeda dari pengguna/principalSistem yang membentuk jurnal. FIRST57latest212131/sisaRp10.000 dan semua jurnal sebelumnya tetap; tenantB financialunchanged.

Successkey`ec5539f7-55ce-4682-aea5-d403401cbf14`; distinctparent`99e55e5c-1c74-4f03-b48a-e6dbe5904473` ditolak. Hapusjadwalkey`2660a8ad-7459-4171-8099-0c792c5e1208`; tidak menghapus/membalikBiaya atau jurnal yang sudahterbentuk. Workerdaemon tetap0; flagrunner1 hanya pada satu finite tick di fixture. Baseline ledger sebelumtick disimpan asli, bukan current-minus-oracle. Baselineproteksi metadata sesudahtick hanya dipakai setelahdeltaGL/auditSistem diverifikasi.

Batasbelumterpenuhi:390/gelap, nativeconcurrency/crossengine nonce, creatorinactive, closedperiod/fault/retrygagal, recovery/rehearsal final dan hosted. Hitungantertunda padareader saat ini null→UI“Belumtersedia”; tidak dinyatakan0. Source/appmanifest sama tidak membuktikan alur yang belumdijalankan. QA berhenti tanpa membuka fase/fixtureberat selama root menjalankan operatorpemulihan; **belumGOseluruh69**.
