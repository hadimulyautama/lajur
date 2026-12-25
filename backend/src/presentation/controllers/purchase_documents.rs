//! Closed HTTP query mapping; the authenticated company is never browser-supplied.
use super::{
    filters::Fields,
    receiving::{error_response, success},
};
use crate::{
    bootstrap::Services,
    business::models::{
        Failure, Id,
        purchase_documents::{AssetQuery, AssetStage, Kind, Query, StatusFilter},
    },
    presentation::middleware::internal::VerifiedContext,
};
use laravel::prelude::*;
use std::sync::Arc;

pub fn query(raw: &str, company: Id) -> Result<Query, Failure> {
    let fields = Fields::parse(raw, &["kind", "status"])?;
    Ok(Query {
        company,
        kind: Kind::parse(fields.text("kind", ""))?,
        status: StatusFilter::parse(fields.text("status", "semua"))?,
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
        q: fields.text("q", "").to_owned(),
    })
}
pub fn asset_query(raw: &str, company: Id) -> Result<AssetQuery, Failure> {
    let fields = Fields::parse(raw, &["stage", "status"])?;
    let stage = AssetStage::parse(fields.text("stage", ""))?;
    Ok(AssetQuery {
        company,
        stage,
        status: stage.filter(fields.text("status", "semua"))?,
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
        q: fields.text("q", "").to_owned(),
    })
}
pub async fn assets(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let query = match asset_query(request.uri().query().unwrap_or(""), context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_purchase_documents(context);
    match case.assets(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
pub fn payment_document(raw: &str) -> Result<Id, Failure> {
    let mut fields = url::form_urlencoded::parse(raw.as_bytes());
    match (fields.next(), fields.next()) {
        (Some((key, value)), None) if key == "id" => Id::parse(&value, "id"),
        _ => Err(Failure::invalid("id", "Pilih satu dokumen Pembelian.")),
    }
}
pub async fn payments(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let id = match payment_document(request.uri().query().unwrap_or("")) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let company = context.company().clone();
    let (actor, case) = services.scope_purchase_documents(context);
    match case.payments(&actor, &company, id).await {
        Ok(value) => success(value, 200),
        Err(error) => error_response(error, None),
    }
}
pub async fn documents(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let query = match query(request.uri().query().unwrap_or(""), context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_purchase_documents(context);
    match case.list(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id() -> Id {
        Id::parse("11111111-1111-4111-8111-111111111111", "id").unwrap()
    }
    #[test]
    fn purchase_documents_query_is_closed() {
        for raw in [
            "",
            "kind=pembelian",
            "kind=penawaran&kind=pesanan",
            "kind=penawaran&company_id=x",
            "kind=penawaran&status=lunas",
            "kind=penawaran&page=-1",
            "kind=penawaran&per_page=x",
        ] {
            assert!(query(raw, id()).is_err(), "{raw}");
        }
    }
    #[test]
    fn purchase_documents_defaults_and_search_bytes_are_preserved() {
        let value = query("kind=pesanan&q=%2B%20a", id()).unwrap();
        assert_eq!((value.page, value.per_page, value.q.as_str()), (1, 20, "+ a"));
        assert_eq!((value.kind.as_str(), value.status.as_str()), ("pesanan", "semua"));
    }
    #[test]
    fn asset_documents_query_is_closed_and_status_follows_the_stage() {
        for raw in ["", "stage=retur", "kind=penawaran", "stage=pemesanan&status=lunas", "stage=tagihan&stage=tagihan"] {
            assert!(asset_query(raw, id()).is_err(), "{raw}");
        }
        let value = asset_query("stage=tagihan&status=lunas", id()).unwrap();
        assert_eq!((value.stage.as_str(), value.status.as_str()), ("tagihan", "lunas"));
    }
    #[test]
    fn payments_take_exactly_one_document() {
        let one = "id=11111111-1111-4111-8111-111111111111";
        assert_eq!(payment_document(one).unwrap(), id());
        for raw in ["", "id=x", "scope=stok", &format!("{one}&{one}"), &format!("{one}&company_id=x")] {
            assert!(payment_document(raw).is_err(), "{raw}");
        }
    }
}
