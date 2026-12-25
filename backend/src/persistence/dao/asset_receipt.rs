//! Existing77 functions only: no DDL, grants, replacement writer or amount input.
pub use super::combined76::{REGISTRY_SHA,PRESENT_SQL,REGISTRY_SQL};
pub const CONTEXT_SQL:&str=r#"
WITH p AS(SELECT $1::text kind,$2::jsonb p),src AS(
 SELECT d.perusahaan_id,d.id,d.nomor,v.revisi,v.snapshot,r.id receipt,r.revisi receipt_revision,r.tanggal_penguasaan,
 lajur.akun_pembelian_default77() defaults
 FROM lajur.dokumen_pembelian65 d
 JOIN LATERAL(SELECT *FROM lajur.versi_dokumen_pembelian65 v WHERE(v.perusahaan_id,v.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)v ON true
 JOIN LATERAL(SELECT *FROM lajur.penerimaan_pembelian65 r WHERE(r.perusahaan_id,r.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)r ON true,p
 WHERE d.id=(p.p->>'document_id')::uuid AND d.jenis IN('pesanan','pembelian')AND v.status='disetujui'AND r.status='diterima'
 AND EXISTS(SELECT FROM lajur.versi_dokumen_pembelian65 purpose WHERE(purpose.perusahaan_id,purpose.dokumen_id,purpose.revisi)=(d.perusahaan_id,d.id,1)AND NOT(purpose.snapshot?'tujuan')))
SELECT jsonb_build_object('company_id',s.perusahaan_id,'document_id',s.id,'number',s.nomor,'supplier',s.snapshot->'pemasok'->>'nama',
 'document_revision',s.revisi,'receipt_id',s.receipt,'receipt_revision',s.receipt_revision,'controlled_on',s.tanggal_penguasaan,
 'defaults_revision',(s.defaults->>'revision')::integer,'advance_account',s.defaults->>'advance_account','payable_account',s.defaults->>'payable_account',
 'recognized',EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 h WHERE(h.perusahaan_id,h.dokumen_id)=(s.perusahaan_id,s.id)),
 'invoiced',EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 h WHERE(h.perusahaan_id,h.dokumen_id)=(s.perusahaan_id,s.id)),
 'lines',(SELECT jsonb_agg(jsonb_build_object('id',i.id,'label',x->>'nama','quantity',x->>'jumlah','unit',x->>'satuan','estimate_minor',i.jumlah_minor::bigint::text)ORDER BY i.urutan)
 FROM lajur.item_dokumen_pembelian65 i CROSS JOIN LATERAL jsonb_array_elements(s.snapshot->'isian'->'item')x
 WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(s.perusahaan_id,s.id,s.revisi)AND(x->>'id')::uuid=i.id))FROM src s"#;
// Account candidates remain ordinary tenant-scoped reads. Public77 validates the
// final account binding under its own locks; these are never permission grants.
pub const CHOICES_SQL:&str=r#"
WITH RECURSIVE kas(company,kode)AS(SELECT perusahaan_id,kode FROM lajur.rekening WHERE kode='1100'AND kategori='aset' UNION SELECT r.perusahaan_id,r.kode FROM lajur.rekening r JOIN kas k ON(r.perusahaan_id,r.induk_kode)=(k.company,k.kode)WHERE r.kategori='aset'),p AS(SELECT $1::text kind,$2::jsonb p),defaults AS(SELECT lajur.akun_pembelian_default77()profile),candidate AS(
 SELECT r.kode value,r.kode||' · '||r.nama label FROM lajur.rekening r,p,defaults
 WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)
 AND EXISTS(SELECT FROM lajur.dokumen_pembelian65 d WHERE(d.perusahaan_id,d.id)=(r.perusahaan_id,(p.p->>'document_id')::uuid))
 AND CASE WHEN p.p->>'account_kind'='asset' THEN r.kategori='aset'AND r.saldo_normal='debit'
 AND NOT EXISTS(SELECT FROM lajur.profil_persediaan z WHERE(z.perusahaan_id,z.akun_persediaan)=(r.perusahaan_id,r.kode))
 AND NOT EXISTS(SELECT FROM kas k WHERE(k.company,k.kode)=(r.perusahaan_id,r.kode))
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok z WHERE(z.perusahaan_id,z.akun_persediaan)=(r.perusahaan_id,r.kode))
 AND r.kode<>defaults.profile->>'advance_account'
 ELSE r.kategori='liabilitas'AND r.saldo_normal='kredit'AND r.kode<>defaults.profile->>'payable_account' END
 AND strpos(lower(r.kode||' '||r.nama),lower(p.p->>'q'))>0 ORDER BY r.kode LIMIT 21 OFFSET((($2::jsonb->>'page')::integer-1)*20)),numbered AS(SELECT *,row_number()OVER()n FROM candidate)
SELECT jsonb_build_object('items',coalesce((SELECT jsonb_agg(jsonb_build_object('value',value,'label',label)ORDER BY n)FROM numbered WHERE n<=20),'[]'::jsonb),
 'page',($2::jsonb->>'page')::integer,'more',EXISTS(SELECT FROM numbered WHERE n=21))"#;
pub const PREVIEW_SQL:&str=r#"
WITH p AS(SELECT $1::jsonb p),snap AS(
 SELECT lajur.pratinjau_serah_terima_aset77((p->>'document_id')::uuid,(p->>'receipt_id')::uuid,(p->>'document_revision')::integer,
 (p->>'receipt_revision')::integer,(p->>'recognized_on')::date,'tanpa_ppn_biaya_bunga',p->>'unbilled_account',p->'accounts',
 (p->>'defaults_revision')::integer,p->>'reference')s FROM p),amounts AS(
 SELECT u->>'asset_account'account,sum((u->>'basis_minor')::bigint)amount FROM snap,jsonb_array_elements(s->'units')u GROUP BY u->>'asset_account'),
 lines AS(SELECT account,amount debit,0::bigint credit FROM amounts UNION ALL SELECT s->>'unbilled_account',0::bigint,(s->>'basis_minor')::bigint FROM snap)
SELECT jsonb_build_object('company_id',s->'company_id','document_id',s->'document_id','receipt_id',s->'receipt_id',
 'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'),'recognized_on',s->>'date','total_minor',s->>'basis_minor','asset_count',jsonb_array_length(s->'units'),
 'journal',(SELECT jsonb_agg(jsonb_build_object('account',account,'debit_minor',debit::text,'credit_minor',credit::text)ORDER BY account)FROM lines))FROM snap"#;
// Exact retry goes straight to this public atomic writer. It owns nonce matching
// before checking current defaults. Do not inspect private77 tables or infer a
// request ACK from document recognition status.
pub const APPLY_SQL:&str=r#"
WITH p AS(SELECT $1::jsonb p),applied AS(
 SELECT p,lajur.simpan_serah_terima_aset77((p->>'request_id')::uuid,(p->>'document_id')::uuid,(p->>'receipt_id')::uuid,
 (p->>'document_revision')::integer,(p->>'receipt_revision')::integer,(p->>'recognized_on')::date,'tanpa_ppn_biaya_bunga',p->>'unbilled_account',p->'accounts',
 (p->>'defaults_revision')::integer,p->>'reference',p->>'fingerprint')receipt FROM p)
SELECT jsonb_build_object('company_id',p->'company_id','document_id',p->'document_id','receipt_id',receipt,'request_id',p->'request_id')FROM applied"#;
