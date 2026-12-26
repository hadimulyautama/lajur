//! Closed list query: unknown and repeated names are refused, never ignored.
use crate::business::models::Failure;
use std::collections::BTreeMap;

pub(super) struct Fields(BTreeMap<String, String>);
impl Fields {
    pub(super) fn parse(raw: &str, names: &[&str]) -> Result<Self, Failure> {
        let mut fields = BTreeMap::new();
        for (key, value) in url::form_urlencoded::parse(raw.as_bytes()) {
            if !(["q", "page", "per_page"].contains(&key.as_ref())
                || names.contains(&key.as_ref()))
                || fields.insert(key.into_owned(), value.into_owned()).is_some()
            {
                return Err(Failure::invalid("filter", "Filter berulang atau tidak tersedia."));
            }
        }
        Ok(Self(fields))
    }
    pub(super) fn text<'a>(&'a self, name: &str, default: &'a str) -> &'a str {
        self.0.get(name).map_or(default, String::as_str)
    }
    pub(super) fn number(&self, name: &str, default: u32) -> Result<u32, Failure> {
        self.0.get(name).map_or(Ok(default), |value| {
            value
                .parse()
                .map_err(|_| Failure::invalid(name, "Halaman tidak sah."))
        })
    }
}
