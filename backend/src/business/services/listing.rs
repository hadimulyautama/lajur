//! Rules every paged read shares: bounded filters and a page that adds up.
use super::input::Day;
use crate::business::models::{Actor, Failure, reads::Snapshot};
use std::collections::BTreeSet;

fn inconsistent() -> Failure {
    Failure {
        code: "unavailable",
        field: String::new(),
        message: "Daftar belum dapat dipastikan. Coba lagi.",
    }
}
pub fn search(q: &str, page: u32, per_page: u32) -> Result<(), Failure> {
    if q.chars().count() > 160 || q.chars().any(char::is_control) {
        return Err(Failure::invalid("q", "Pencarian maksimal 160 karakter."));
    }
    if !(1..=10_000).contains(&page) || ![10, 20, 50, 100].contains(&per_page) {
        return Err(Failure::invalid("page", "Halaman atau jumlah per halaman tidak sah."));
    }
    Ok(())
}
/// Canonical, non-negative minor units.
pub fn amount(value: &str) -> bool {
    value
        .parse::<i64>()
        .is_ok_and(|minor| minor >= 0 && minor.to_string() == value)
}
pub fn day(value: &str) -> bool {
    Day::parse(value, "date").is_ok()
}
/// `row` names each entry and says whether it belongs to the requested list.
pub fn verify<'a, T: 'a, K: Ord>(
    actor: &Actor,
    (number, per_page): (u32, u32),
    snapshot: &'a Snapshot<T>,
    row: impl Fn(&'a T) -> (K, bool),
) -> Result<(), Failure> {
    if snapshot.documents.pagination.total.is_none() {
        return Err(inconsistent());
    }
    verify_uncounted(actor, (number, per_page), snapshot, row)
}
/// Same rules for a list whose source may not report how many rows exist.
pub fn verify_uncounted<'a, T: 'a, K: Ord>(
    actor: &Actor,
    (number, per_page): (u32, u32),
    snapshot: &'a Snapshot<T>,
    row: impl Fn(&'a T) -> (K, bool),
) -> Result<(), Failure> {
    if snapshot.company_id != actor.company {
        return Err(Failure::forbidden());
    }
    let page = &snapshot.documents;
    let info = &page.pagination;
    let shown = u64::from(number - 1) * u64::from(per_page) + page.items.len() as u64;
    if info.page != number
        || info.per_page != per_page
        || page.items.len() > per_page as usize
        || !page.items.is_empty()
            && info.total.is_some_and(|total| shown > total || info.more != (shown < total))
        || info.more && page.items.len() < per_page as usize
        || page.items.is_empty() && info.more
    {
        return Err(inconsistent());
    }
    let mut seen = BTreeSet::new();
    for item in &page.items {
        let (id, valid) = row(item);
        if !valid || !seen.insert(id) {
            return Err(inconsistent());
        }
    }
    Ok(())
}
