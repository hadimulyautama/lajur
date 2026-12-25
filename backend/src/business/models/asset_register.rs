//! Asset register list. Reading it never recognises or depreciates anything.
use super::{Failure, Id};

pub const FILTERS: [&str; 5] = ["semua", "belum_tiba", "belum_siap", "siap", "diretur"];
#[derive(Clone, Debug)]
pub struct RegisterQuery {
    pub company: Id,
    pub q: String,
    pub status: &'static str,
    pub page: u32,
    pub per_page: u32,
}
impl RegisterQuery {
    pub fn status(value: &str) -> Result<&'static str, Failure> {
        let found = FILTERS.into_iter().find(|option| *option == value);
        found.ok_or_else(|| Failure::invalid("status", "Status aset tidak tersedia."))
    }
}
/// Stored facts and the proof found for them, before any figure is trusted.
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct AssetFacts {
    pub id: Id,
    pub number: String,
    pub name: String,
    pub category: String,
    pub mode: String,
    pub arrived: bool,
    pub ready: bool,
    pub acquisition: Option<Acquisition>,
    pub returns: Vec<AssetReturn>,
    pub adjusted: Option<AdjustedBook>,
    pub schedule: Option<String>,
    pub next_date: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Acquisition {
    pub id: Id,
    pub recognitions: u32,
    pub recognized: Option<String>,
    pub depreciated: String,
    pub proven: bool,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct AssetReturn {
    pub acquisition_id: Id,
    pub cost: String,
    pub accumulated: String,
    pub carrying: String,
    pub gain: String,
    pub vat: String,
}
/// Book value after component adjustments, as the ledger function proves it.
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct AdjustedBook {
    pub asset: Id,
    pub company: Id,
    pub version: u32,
    pub cost: i64,
    pub accumulated: i64,
    pub book_value: i64,
    pub book_verified: bool,
    pub pending_count: u64,
    pub pending_minor: String,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
pub struct RegisteredAsset {
    pub id: Id,
    pub number: String,
    pub name: String,
    pub category: String,
    pub receiving: String,
    pub depreciation: String,
    pub acquisition: String,
    pub recognized_minor: Option<String>,
    pub depreciated_minor: Option<String>,
    /// Absent unless its journals reconcile.
    pub book_minor: Option<String>,
}
