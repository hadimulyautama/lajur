//! Expense, recurring-schedule and prepaid lists. Reading them never posts.
use super::{Failure, Id, reads::Choice};

fn pick(
    options: &[&'static str],
    value: &str,
    field: &str,
    message: &'static str,
) -> Result<&'static str, Failure> {
    options
        .iter()
        .find(|option| **option == value)
        .copied()
        .ok_or_else(|| Failure::invalid(field, message))
}
macro_rules! closed {
    ($name:ident, $field:literal, $message:literal, [$($value:literal),+]) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq)]
        pub struct $name(&'static str);
        impl $name {
            pub const VALUES: &'static [&'static str] = &[$($value),+];
            pub fn parse(value: &str) -> Result<Self, Failure> {
                pick(Self::VALUES, value, $field, $message).map(Self)
            }
            pub fn as_str(self) -> &'static str {
                self.0
            }
        }
    };
}
closed!(ExpenseStatus, "status", "Status biaya tidak tersedia.", ["semua", "draf", "belum", "sebagian", "lunas"]);
closed!(ExpenseKind, "kind", "Jenis biaya tidak tersedia.", ["semua", "sekali", "berulang"]);
closed!(ExpenseOrder, "order", "Urutan biaya tidak tersedia.", ["tanggal_desc", "tanggal_asc", "jumlah_desc", "jumlah_asc", "nomor_asc"]);
closed!(ScheduleStatus, "status", "Status jadwal tidak tersedia.", ["semua", "aktif", "dijeda", "selesai", "tertahan", "dihentikan"]);

#[derive(Clone, Debug)]
pub struct ExpenseQuery {
    pub company: Id,
    pub q: String,
    pub status: ExpenseStatus,
    pub kind: ExpenseKind,
    pub order: ExpenseOrder,
    pub from: Option<String>,
    pub to: Option<String>,
    pub payee: Option<Id>,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
pub struct ScheduleQuery {
    pub company: Id,
    pub q: String,
    pub status: ScheduleStatus,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
pub struct PrepaidQuery {
    pub company: Id,
    pub q: String,
    pub page: u32,
    pub per_page: u32,
}
/// Contacts offered by the payee filter; the selected one is always included.
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Payees {
    pub company_id: Id,
    pub items: Vec<Choice>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Expense {
    pub id: Id,
    pub number: String,
    pub date: String,
    pub reference: String,
    pub payees: String,
    pub item_count: u32,
    pub recurring: bool,
    pub status: String,
    pub total_minor: String,
    pub paid_minor: String,
    pub remaining_minor: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct LastRun {
    pub date: String,
    pub succeeded: bool,
    pub reason: Option<String>,
    pub document: Option<Choice>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Schedule {
    pub id: Id,
    pub number: String,
    pub reference: String,
    pub interval_months: u32,
    /// Absent when a stored item amount cannot be read as money.
    pub amount_minor: Option<String>,
    pub next_date: Option<String>,
    /// The next date has arrived and the document is still being formed.
    pub due: bool,
    pub last_run: Option<LastRun>,
    pub status: String,
    /// `siap` only with a recent, healthy heartbeat of the scheduler.
    pub worker: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Prepaid {
    pub id: Id,
    pub number: String,
    pub reference: String,
    pub date: String,
    pub amount_minor: String,
    pub recognized_minor: String,
    pub remaining_minor: String,
    pub next_date: Option<String>,
    pub overdue: bool,
    pub status: String,
    pub failure_reason: Option<String>,
    pub retry_at: Option<String>,
}
