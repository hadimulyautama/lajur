CREATE TABLE IF NOT EXISTS configuration_records(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, code TEXT NOT NULL, name TEXT NOT NULL,
 attributes_json TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 revision INTEGER NOT NULL CHECK(revision>0), created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), UNIQUE(kind,code)
);
CREATE TABLE IF NOT EXISTS configuration_versions(
 id TEXT PRIMARY KEY, record_id TEXT NOT NULL REFERENCES configuration_records(id), revision INTEGER NOT NULL,
 snapshot_json TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(record_id,revision)
);
CREATE TRIGGER IF NOT EXISTS configuration_versions_immutable_update BEFORE UPDATE ON configuration_versions
BEGIN SELECT RAISE(ABORT,'Versi pengaturan immutable'); END;
CREATE TRIGGER IF NOT EXISTS configuration_versions_immutable_delete BEFORE DELETE ON configuration_versions
BEGIN SELECT RAISE(ABORT,'Versi pengaturan immutable'); END;
CREATE TABLE IF NOT EXISTS master_extensions(
 entity_kind TEXT NOT NULL CHECK(entity_kind IN ('accounts','contacts','products')),
 entity_id TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 metadata_json TEXT NOT NULL DEFAULT '{}', revision INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(entity_kind,entity_id)
);
CREATE TABLE IF NOT EXISTS master_versions(
 id TEXT PRIMARY KEY, entity_kind TEXT NOT NULL, entity_id TEXT NOT NULL, revision INTEGER NOT NULL,
 snapshot_json TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(entity_kind,entity_id,revision)
);
CREATE TRIGGER IF NOT EXISTS master_versions_immutable_update BEFORE UPDATE ON master_versions
BEGIN SELECT RAISE(ABORT,'Versi master immutable'); END;
CREATE TRIGGER IF NOT EXISTS master_versions_immutable_delete BEFORE DELETE ON master_versions
BEGIN SELECT RAISE(ABORT,'Versi master immutable'); END;
CREATE TABLE IF NOT EXISTS document_templates(
 id TEXT PRIMARY KEY, channel TEXT NOT NULL CHECK(channel IN ('layout','email','whatsapp')),
 event_code TEXT NOT NULL, name TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
 availability TEXT NOT NULL CHECK(availability IN ('available','plan_gated','unconfirmed')),
 revision INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL, UNIQUE(channel,event_code)
);
CREATE TABLE IF NOT EXISTS template_versions(
 id TEXT PRIMARY KEY, template_id TEXT NOT NULL REFERENCES document_templates(id), revision INTEGER NOT NULL,
 snapshot_json TEXT NOT NULL, actor_id TEXT REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(template_id,revision)
);
CREATE TRIGGER IF NOT EXISTS template_versions_immutable_update BEFORE UPDATE ON template_versions
BEGIN SELECT RAISE(ABORT,'Versi template immutable'); END;
CREATE TRIGGER IF NOT EXISTS template_versions_immutable_delete BEFORE DELETE ON template_versions
BEGIN SELECT RAISE(ABORT,'Versi template immutable'); END;
CREATE TABLE IF NOT EXISTS number_counters(
 document_kind TEXT PRIMARY KEY, next_value INTEGER NOT NULL CHECK(next_value>0)
);
-- Built-in inert templates; no private source templates copied.
INSERT OR IGNORE INTO document_templates VALUES('layout-purchase_return','layout','purchase_return','Retur Pembelian','Retur Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-purchase_return_delivery','layout','purchase_return_delivery','Surat Jalan Retur Pembelian','Surat Jalan Retur Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-receipt','layout','receipt','Kuitansi','Kuitansi {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-cash','layout','cash','Kirim/Terima Dana','Kirim/Terima Dana {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-tax_invoice','layout','tax_invoice','Faktur Pajak','Faktur Pajak {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-transfer','layout','transfer','Transfer Dana','Transfer Dana {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-shipping_label','layout','shipping_label','Label Pengiriman','Label Pengiriman {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-goods_receipt','layout','goods_receipt','Bukti Terima Barang','Bukti Terima Barang {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-payment_summary','layout','payment_summary','Rekap Pembayaran','Rekap Pembayaran {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-expense','layout','expense','Biaya','Biaya {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-manual','layout','manual','Jurnal Umum','Jurnal Umum {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-warehouse_transfer','layout','warehouse_transfer','Transfer Gudang','Transfer Gudang {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-payable','layout','payable','Hutang','Hutang {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-receivable','layout','receivable','Piutang','Piutang {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-receivable_payment','layout','receivable_payment','Terima Pembayaran Piutang','Terima Pembayaran Piutang {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-production','layout','production','Perintah Produksi','Perintah Produksi {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-stock_adjustment','layout','stock_adjustment','Penyesuaian Stok','Penyesuaian Stok {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-material_request','layout','material_request','Permintaan Material','Permintaan Material {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-material_issue','layout','material_issue','Pengeluaran Material','Pengeluaran Material {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-asset_label','layout','asset_label','Label Aset Tetap','Label Aset Tetap {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-document_receipt','layout','document_receipt','Tanda Terima Dokumen','Tanda Terima Dokumen {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-invoice','layout','invoice','Faktur Penjualan','Faktur Penjualan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-invoice_alternative','layout','invoice_alternative','Faktur Penjualan Alternatif','Faktur Penjualan Alternatif {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-combined_sale','layout','combined_sale','Gabungan Faktur Penjualan','Gabungan Faktur Penjualan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','plan_gated',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-delivery','layout','delivery','Surat Jalan','Surat Jalan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-order','layout','order','Pemesanan','Pemesanan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-order_alternative','layout','order_alternative','Order Alternatif','Order Alternatif {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-quote','layout','quote','Penawaran','Penawaran {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-return','layout','return','Retur','Retur {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-return_delivery','layout','return_delivery','Surat Jalan Retur','Surat Jalan Retur {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-purchase_invoice','layout','purchase_invoice','Faktur Pembelian','Faktur Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-combined_purchase','layout','combined_purchase','Gabungan Faktur Pembelian','Gabungan Faktur Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','unconfirmed',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-purchase_order','layout','purchase_order','Pesanan Pembelian','Pesanan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('layout-purchase_quote','layout','purchase_quote','Penawaran Pembelian','Penawaran Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-spend','email','spend','Kirim Dana','Kirim Dana {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-receive','email','receive','Terima Dana','Terima Dana {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-expense_payment','email','expense_payment','Pembayaran Biaya','Pembayaran Biaya {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-purchase_payment','email','purchase_payment','Pembayaran Pembelian','Pembayaran Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-invoice_payment','email','invoice_payment','Pembayaran Tagihan','Pembayaran Tagihan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-purchase_order','email','purchase_order','Pesanan Pembelian','Pesanan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-order_payment','email','order_payment','Pembayaran Pemesanan','Pembayaran Pemesanan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-purchase_order_payment','email','purchase_order_payment','Pembayaran Pesanan Pembelian','Pembayaran Pesanan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-payment_summary','email','payment_summary','Rekap Pembayaran','Rekap Pembayaran {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-purchase_invoice','email','purchase_invoice','Tagihan Pembelian','Tagihan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-quote','email','quote','Penawaran','Penawaran {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-invoice','email','invoice','Tagihan','Tagihan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-order','email','order','Pemesanan','Pemesanan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-purchase_quote','email','purchase_quote','Penawaran Pembelian','Penawaran Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-delivery','email','delivery','Pengiriman','Pengiriman {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('email-purchase_delivery','email','purchase_delivery','Pengiriman Pembelian','Pengiriman Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-spend','whatsapp','spend','Kirim Dana','Kirim Dana {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-receive','whatsapp','receive','Terima Dana','Terima Dana {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-expense_payment','whatsapp','expense_payment','Pembayaran Biaya','Pembayaran Biaya {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-purchase_payment','whatsapp','purchase_payment','Pembayaran Pembelian','Pembayaran Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-invoice_payment','whatsapp','invoice_payment','Pembayaran Tagihan','Pembayaran Tagihan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-purchase_order','whatsapp','purchase_order','Pesanan Pembelian','Pesanan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-order_payment','whatsapp','order_payment','Pembayaran Pemesanan','Pembayaran Pemesanan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-purchase_order_payment','whatsapp','purchase_order_payment','Pembayaran Pesanan Pembelian','Pembayaran Pesanan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-payment_summary','whatsapp','payment_summary','Rekap Pembayaran','Rekap Pembayaran {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-purchase_invoice','whatsapp','purchase_invoice','Tagihan Pembelian','Tagihan Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-quote','whatsapp','quote','Penawaran','Penawaran {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-invoice','whatsapp','invoice','Tagihan','Tagihan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-order','whatsapp','order','Pemesanan','Pemesanan {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-purchase_quote','whatsapp','purchase_quote','Penawaran Pembelian','Penawaran Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-delivery','whatsapp','delivery','Pengiriman','Pengiriman {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO document_templates VALUES('whatsapp-purchase_delivery','whatsapp','purchase_delivery','Pengiriman Pembelian','Pengiriman Pembelian {document_number}','{company_name}
{document_title} {document_number}
Kepada: {contact_name}
Tanggal: {document_date}
Jatuh tempo: {due_date}

{items}

Total: {total}
Dibayar: {paid}
Sisa: {remaining}

{description}','available',1,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
