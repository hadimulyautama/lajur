//! One row shape for every sales list; reading it never posts.
use super::{Failure, Id};

/// A list and the filter values that exist for it, besides `semua`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SalesStage {
    name: &'static str,
    statuses: &'static [&'static str],
}
const STAGES: &[SalesStage] = &[
    SalesStage { name: "penawaran", statuses: &["draf", "terkirim", "diterima", "ditolak", "dihapus"] },
    SalesStage { name: "pemesanan", statuses: &["open", "dihapus"] },
    SalesStage { name: "pengiriman", statuses: &["tercatat", "dihapus"] },
    SalesStage { name: "jasa", statuses: &["draf", "diposting"] },
    SalesStage {
        name: "barang",
        statuses: &["belum_dibayar", "sebagian", "lunas", "kredit_pelanggan", "dihapus"],
    },
];
impl SalesStage {
    pub fn as_str(self) -> &'static str {
        self.name
    }
    pub fn knows(self, status: &str) -> bool {
        self.statuses.contains(&status)
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SalesFilter {
    pub stage: SalesStage,
    /// `None` lists every document that has not been removed.
    pub status: Option<&'static str>,
}
impl SalesFilter {
    pub fn parse(stage: &str, status: &str) -> Result<Self, Failure> {
        let stage = *STAGES
            .iter()
            .find(|known| known.name == stage)
            .ok_or_else(|| Failure::invalid("stage", "Daftar Penjualan tidak tersedia."))?;
        if status == "semua" {
            return Ok(Self { stage, status: None });
        }
        let status = stage
            .statuses
            .iter()
            .find(|known| **known == status)
            .ok_or_else(|| Failure::invalid("status", "Status tidak tersedia untuk daftar ini."))?;
        Ok(Self { stage, status: Some(status) })
    }
}
#[derive(Clone, Debug)]
pub struct SalesQuery {
    pub company: Id,
    pub filter: SalesFilter,
    pub q: String,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct SalesDocument {
    pub id: Id,
    pub number: String,
    pub date: String,
    pub due_date: Option<String>,
    pub customer: String,
    pub status: String,
    /// Absent for a delivery, which lists a quantity instead.
    pub total_minor: Option<String>,
    /// Receivable and customer credit exist for goods invoices only.
    pub remaining_minor: Option<String>,
    pub credit_minor: Option<String>,
    pub delivery: Option<Delivery>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Delivery {
    pub order_number: String,
    pub item: String,
    pub quantity: String,
    pub unit: String,
}
