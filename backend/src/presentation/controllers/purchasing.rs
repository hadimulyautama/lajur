use super::receiving::{error_response, success};
use crate::{
    bootstrap::Services,
    business::models::{
        Failure, Id,
        purchasing::{Command, Kind},
        purchasing_reads::{AccountKind, ReadKind, ReadQuery},
    },
    presentation::middleware::{gate::VerifiedBody, internal::VerifiedContext},
};
use laravel::prelude::*;
use std::{collections::BTreeMap, sync::Arc};

fn query(raw: &str, kind: ReadKind, id: Option<String>, company: Id) -> Result<ReadQuery, Failure> {
    let allowed: &[&str] = match kind {
        ReadKind::Sources | ReadKind::Documents => &["q", "kind", "page", "per_page"],
        ReadKind::Source => &["kind"],
        ReadKind::Choices => &["q", "kind", "selected", "page"],
        ReadKind::History|ReadKind::Payments => &["page", "per_page"],
        _ => &[],
    };
    let mut values = BTreeMap::new();
    for (k, v) in url::form_urlencoded::parse(raw.as_bytes()) {
        if !allowed.contains(&k.as_ref()) || values.insert(k.into_owned(), v.into_owned()).is_some()
        {
            return Err(Failure::invalid(
                "filter",
                "Filter berulang atau tidak tersedia.",
            ));
        }
    }
    let number = |key: &str, default: u32| -> Result<u32, Failure> {
        values
            .get(key)
            .map(|v| {
                v.parse::<u32>()
                    .map_err(|_| Failure::invalid(key, "Nomor halaman tidak sah."))
            })
            .unwrap_or(Ok(default))
    };
    let document_kind = if matches!(
        kind,
        ReadKind::Sources | ReadKind::Source | ReadKind::Documents
    ) {
        Some(match values.get("kind").map(|v| v.as_str()) {
            Some("invoice") => Kind::Invoice,
            Some("return") => Kind::Return,
            Some("refund") => Kind::Refund,
            _ => return Err(Failure::invalid("kind", "Pilih jenis dokumen Pembelian.")),
        })
    } else {
        None
    };
    let account_kind = if kind == ReadKind::Choices {
        Some(match values.get("kind").map(|v| v.as_str()) {
            Some("payable_account") => AccountKind::Payable,
            Some("vendor_credit_account") => AccountKind::VendorCredit,
            Some("asset_gain_account") => AccountKind::AssetGain,
            Some("cash_account") => AccountKind::Cash,
            _ => {
                return Err(Failure::invalid(
                    "kind",
                    "Jenis pilihan akun tidak tersedia.",
                ));
            }
        })
    } else {
        None
    };
    Ok(ReadQuery {
        company,
        kind,
        id: id.map(|v| Id::parse(&v, "id")).transpose()?,
        document_kind,
        account_kind,
        selected: values.get("selected").cloned(),
        q: values.get("q").cloned().unwrap_or_default(),
        page: number("page", 1)?,
        per_page: number("per_page", 20)?,
    })
}
fn context(request: &Request) -> Result<Arc<VerifiedContext>, Failure> {
    request
        .extension::<Arc<VerifiedContext>>()
        .cloned()
        .ok_or_else(Failure::forbidden)
}
async fn read(s: Inject<Services>, r: Request, kind: ReadKind, id: Option<String>) -> Response {
    let ctx = match context(&r) {
        Ok(v) => v,
        Err(e) => return error_response(e, None),
    };
    if super::asset_receipt::is_read(r.uri().query().unwrap_or("")) {return super::asset_receipt::read(s,r,ctx,kind,id).await;}
    let q = match query(
        r.uri().query().unwrap_or(""),
        kind,
        id,
        ctx.company().clone(),
    ) {
        Ok(v) => v,
        Err(e) => return error_response(e, None),
    };
    let (actor, use_case, _) = s.scope_purchasing(ctx);
    match use_case.read(&actor, q).await {
        Ok(v) => success(v, 200),
        Err(e) => error_response(e, None),
    }
}
pub async fn sources(s: Inject<Services>, r: Request) -> Response {
    read(s, r, ReadKind::Sources, None).await
}
pub async fn source(s: Inject<Services>, Params(id): Params<String>, r: Request) -> Response {
    read(s, r, ReadKind::Source, Some(id)).await
}
pub async fn choices(s: Inject<Services>, r: Request) -> Response {
    read(s, r, ReadKind::Choices, None).await
}
pub async fn documents(s: Inject<Services>, r: Request) -> Response {
    read(s, r, ReadKind::Documents, None).await
}
pub async fn document(s: Inject<Services>, Params(id): Params<String>, r: Request) -> Response {
    read(s, r, ReadKind::Document, Some(id)).await
}
pub async fn history(s: Inject<Services>, Params(id): Params<String>, r: Request) -> Response {
    read(s, r, ReadKind::History, Some(id)).await
}
pub async fn payments(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{
    read(s,r,ReadKind::Payments,Some(id)).await
}
pub async fn request_status(
    s: Inject<Services>,
    Params(id): Params<String>,
    r: Request,
) -> Response {
    read(s, r, ReadKind::Request, Some(id)).await
}
async fn command(s: Inject<Services>, r: Request, writing: bool) -> Response {
    let ctx = match context(&r) {
        Ok(v) => v,
        Err(e) => return error_response(e, None),
    };
    if super::asset_receipt::is_command(&r){return super::asset_receipt::command(s,r,ctx,writing).await;}
    let cmd = match r
        .extension::<VerifiedBody>()
        .and_then(|b| serde_json::from_slice::<Command>(&b.0).ok())
    {
        Some(v) => v,
        None => {
            return error_response(
                Failure::invalid(
                    "body",
                    "Format atau kolom transaksi Pembelian tidak sesuai.",
                ),
                None,
            );
        }
    };
    let key = cmd.request_id.clone();
    let (actor, use_case, today) = s.scope_purchasing(ctx);
    if writing {
        match use_case.apply(&actor, cmd, today).await {
            Ok(v) => {
                let status = if v.replayed { 200 } else { 201 };
                success(v, status)
            }
            Err(e) => error_response(e, Some(&key)),
        }
    } else {
        match use_case.preview(&actor, cmd, today).await {
            Ok(v) => success(v, 200),
            Err(e) => error_response(e, Some(&key)),
        }
    }
}
pub async fn preview(s: Inject<Services>, r: Request) -> Response {
    command(s, r, false).await
}
pub async fn apply(s: Inject<Services>, r: Request) -> Response {
    command(s, r, true).await
}

#[cfg(test)]
mod tests {
    use super::*;
    fn company() -> Id {
        Id::parse("11111111-1111-4111-8111-111111111111", "company").unwrap()
    }
    #[test]
    fn duplicate_unknown_and_actor_query_fields_rejected() {
        for raw in [
            "kind=invoice&kind=return",
            "kind=invoice&actor_id=1",
            "kind=invoice&company_id=other",
            "kind=invoice&limit=999",
        ] {
            assert!(query(raw, ReadKind::Documents, None, company()).is_err());
        }
    }
    #[test]
    fn exact_company_and_defaults_from_verified_context() {
        let q = query(
            "kind=invoice&q=dua%20kata",
            ReadKind::Documents,
            None,
            company(),
        )
        .unwrap();
        assert_eq!(q.company, company());
        assert_eq!(q.q, "dua kata");
        assert_eq!((q.page, q.per_page), (1, 20));
    }
    #[test]
    fn status_endpoint_accepts_no_repost_or_filter() {
        for raw in ["kind=invoice", "action=create", "q=anything"] {
            assert!(
                query(
                    raw,
                    ReadKind::Request,
                    Some(company().as_str().into()),
                    company()
                )
                .is_err()
            );
        }
    }
}
