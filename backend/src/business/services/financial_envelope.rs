//! Shared request boundary, not an accounting writer or a client-side balance check.
use super::input::text;
use crate::business::models::{Actor, Failure, Id, financial_document::DocumentAction as Action};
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
    validate_document_identity(actor, identity.company, identity.request, identity.document,
                               identity.revision, identity.action)?;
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
/// Common request/document boundary for canonical writers assigning their own
/// event ID. No event ID is fabricated to reuse a client-assigned-event shape.
pub fn validate_document_identity(
    actor: &Actor, company: &Id, request: &Id, document: &Id,
    revision: u32, action: Action,
) -> Result<(), Failure> {
    crate::business::services::authority::require_company_admin(actor, company)?;
    if revision > 1_000_000 || (action == Action::Create) != (revision == 0) {
        return Err(Failure::invalid("revision", "Versi dokumen tidak sesuai."));
    }
    if request == document {
        return Err(Failure::invalid("request_id", "Identitas permintaan dan dokumen harus berbeda."));
    }
    Ok(())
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

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_adapter_uses_the_same_snapshot_syntax_and_write_requirement() {
        let valid = "a0".repeat(32);
        for writing in [false, true] {
            assert!(validate_fingerprint(Some(&valid), writing).is_ok());
            for invalid in ["", "a", &"a".repeat(63), &"a".repeat(65), &"A".repeat(64), &"g".repeat(64)] {
                let error = validate_fingerprint(Some(invalid), writing).unwrap_err();
                assert_eq!(error.code, "validation");
                assert_eq!(error.field, "fingerprint");
            }
        }
        assert!(validate_fingerprint(None, false).is_ok());
        assert_eq!(validate_fingerprint(None, true).unwrap_err().field, "fingerprint");
    }
}
