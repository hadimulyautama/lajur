//! Closed HTTP query mapping; the authenticated company is never browser-supplied.
use super::receiving::{error_response, success};
use crate::{
    bootstrap::Services,
    business::models::{
        Failure, Id,
        purchase_documents::{Kind, Query, StatusFilter},
    },
    presentation::middleware::internal::VerifiedContext,
};
use laravel::prelude::*;
use std::{collections::BTreeMap, sync::Arc};

pub fn query(raw: &str, company: Id) -> Result<Query, Failure> {
    let mut fields = BTreeMap::new();
    for (key, value) in url::form_urlencoded::parse(raw.as_bytes()) {
        if !["kind", "q", "status", "page", "per_page"].contains(&key.as_ref())
            || fields.insert(key.into_owned(), value.into_owned()).is_some()
        {
            return Err(Failure::invalid("filter", "Filter berulang atau tidak tersedia."));
        }
    }
    let number = |name: &str, default| match fields.get(name) {
        Some(value) => value
            .parse::<u32>()
            .map_err(|_| Failure::invalid(name, "Halaman tidak sah.")),
        None => Ok(default),
    };
    Ok(Query {
        company,
        kind: Kind::parse(fields.get("kind").map(String::as_str).unwrap_or(""))?,
        status: StatusFilter::parse(fields.get("status").map(String::as_str).unwrap_or("semua"))?,
        page: number("page", 1)?,
        per_page: number("per_page", 20)?,
        q: fields.get("q").cloned().unwrap_or_default(),
    })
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
}
