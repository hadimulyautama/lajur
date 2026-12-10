//! Shared request boundary, not an accounting writer or a client-side balance check.
use super::input::text;
use crate::business::models::{Actor, Failure, Id, purchasing::Action};
use std::collections::BTreeSet;

pub struct Identity<'a> {
    pub company: &'a Id,
    pub request: &'a Id,
    pub event: &'a Id,
    pub document: &'a Id,
    pub revision: u32,
    pub action: Action,
    pub reason: &'a str,
}
pub fn validate_identity(actor: &Actor, identity: Identity<'_>) -> Result<(), Failure> {
    if !actor.company_admin || &actor.company != identity.company {
        return Err(Failure::forbidden());
    }
    if identity.revision > 1_000_000
        || (identity.action == Action::Create) != (identity.revision == 0)
    {
        return Err(Failure::invalid("revision", "Versi dokumen tidak sesuai."));
    }
    if [identity.request, identity.event, identity.document]
        .into_iter()
        .collect::<BTreeSet<_>>()
        .len()
        != 3
    {
        return Err(Failure::invalid(
            "request_id",
            "Identitas permintaan dan dokumen harus berbeda.",
        ));
    }
    text(
        identity.reason,
        240,
        identity.action != Action::Create,
        "reason",
    )
}
pub fn validate_fingerprint(fingerprint: Option<&str>, writing: bool) -> Result<(), Failure> {
    if let Some(value) = fingerprint {
        if value.len() != 64
            || !value
                .bytes()
                .all(|v| v.is_ascii_digit() || (b'a'..=b'f').contains(&v))
        {
            return Err(Failure::invalid("fingerprint", "Periksa dampak terbaru."));
        }
    }
    if writing && fingerprint.is_none() {
        return Err(Failure::invalid(
            "fingerprint",
            "Periksa dampak terbaru sebelum Simpan.",
        ));
    }
    Ok(())
}
