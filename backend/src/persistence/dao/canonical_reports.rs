//! Source76 metadata and a read-only same-snapshot ledger projection.
pub use super::combined76::{REGISTRY_SHA,PRESENT_SQL,REGISTRY_SQL};
pub const READ_SQL:&str=include_str!("canonical_reports.sql");
