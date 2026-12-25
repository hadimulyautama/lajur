//! HTTP mapping for the sales lists; the company comes from the signed context.
use super::{
    filters::Fields,
    receiving::{error_response, success},
};
use crate::{
    bootstrap::Services,
    business::models::{
        Failure, Id,
        sales_documents::{SalesFilter, SalesQuery},
    },
    presentation::middleware::internal::VerifiedContext,
};
use laravel::prelude::*;
use std::sync::Arc;

fn sales_query(raw: &str, company: Id) -> Result<SalesQuery, Failure> {
    let fields = Fields::parse(raw, &["stage", "status"])?;
    Ok(SalesQuery {
        company,
        filter: SalesFilter::parse(fields.text("stage", ""), fields.text("status", "semua"))?,
        q: fields.text("q", "").to_owned(),
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
    })
}
pub async fn list(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match sales_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_sales_documents(context);
    match case.list(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn each_list_accepts_only_its_own_statuses() {
        let id = || Id::parse("00000002-1111-4111-8111-111111111111", "id").unwrap();
        for raw in ["", "stage=retur", "stage=jasa&status=lunas", "stage=pemesanan&status=draf", "stage=jasa&status=", "stage=jasa&stage=barang", "stage=jasa&company=x"] {
            assert!(sales_query(raw, id()).is_err(), "{raw}");
        }
        let query = sales_query("stage=barang&status=kredit_pelanggan&per_page=50", id()).unwrap();
        assert_eq!((query.filter.stage.as_str(), query.filter.status, query.per_page), ("barang", Some("kredit_pelanggan"), 50));
        assert!(sales_query("stage=pengiriman", id()).unwrap().filter.status.is_none());
    }
}
