use crate::{
    bootstrap::Services,
    business::models::{
        Command, Failure, Id,
        reads::{ReadKind, ReadQuery},
    },
    presentation::middleware::{gate::VerifiedBody, internal::VerifiedContext},
};
use laravel::prelude::*;
use serde_json::json;
use std::{collections::BTreeMap, sync::Arc};

pub fn error_response(error: Failure, request_id: Option<&Id>) -> Response {
    let status = match error.code {
        "validation" => 422,
        "unauthenticated" => 401,
        "forbidden" => 403,
        "not_found" => 404,
        "conflict"
        | "duplicate_request"
        | "period_closed"
        | "stock_dependency"
        | "insufficient_source"
        | "expired_preview" => 409,
        _ => 503,
    };
    let fields = if error.field.is_empty() {
        vec![]
    } else {
        vec![json!({"field":error.field,"message":error.message})]
    };
    let mut response = Response::new(Json(
        json!({"code":error.code,"message":error.message,"fields":fields,"request_id":request_id}),
    ))
    .with_status(status);
    response
        .headers_mut()
        .insert("cache-control", "no-store".parse().unwrap());
    response
        .headers_mut()
        .insert("x-content-type-options", "nosniff".parse().unwrap());
    response
}
pub(super) fn success(value: impl serde::Serialize, status: u16) -> Response {
    let mut response = Response::new(Json(value)).with_status(status);
    response
        .headers_mut()
        .insert("cache-control", "no-store".parse().unwrap());
    response
        .headers_mut()
        .insert("x-content-type-options", "nosniff".parse().unwrap());
    response
}
fn context(request: &Request) -> Result<Arc<VerifiedContext>, Failure> {
    request
        .extension::<Arc<VerifiedContext>>()
        .cloned()
        .ok_or_else(Failure::forbidden)
}
fn query(
    request: &Request,
    kind: ReadKind,
    id: Option<String>,
    company: Id,
) -> Result<ReadQuery, Failure> {
    let allowed: &[&str] = match kind {
        ReadKind::Orders => &["q", "page", "per_page"],
        ReadKind::Choices => &["q", "page", "kind", "selected"],
        ReadKind::Receipts => &["q", "page", "per_page", "order_id"],
        ReadKind::History => &["page", "per_page"],
        _ => &[],
    };
    let mut values = BTreeMap::new();
    for (k, v) in url::form_urlencoded::parse(request.uri().query().unwrap_or("").as_bytes()) {
        if !allowed.contains(&k.as_ref()) || values.insert(k.into_owned(), v.into_owned()).is_some()
        {
            return Err(Failure::invalid(
                "filter",
                "Filter berulang atau tidak tersedia.",
            ));
        }
    }
    let number = |name: &str, default: u32| -> Result<u32, Failure> {
        values
            .get(name)
            .map(|v| {
                v.parse::<u32>()
                    .map_err(|_| Failure::invalid(name, "Nomor halaman tidak sah."))
            })
            .unwrap_or(Ok(default))
    };
    Ok(ReadQuery {
        company,
        kind,
        id: id.map(|v| Id::parse(&v, "id")).transpose()?,
        order: values
            .get("order_id")
            .map(|v| Id::parse(v, "order_id"))
            .transpose()?,
        q: values.get("q").cloned().unwrap_or_default(),
        page: number("page", 1)?,
        per_page: number("per_page", 20)?,
        choice_kind: values.get("kind").cloned(),
        selected: values.get("selected").cloned(),
    })
}
async fn read(
    services: Inject<Services>,
    request: Request,
    kind: ReadKind,
    id: Option<String>,
) -> Response {
    let context = match context(&request) {
        Ok(v) => v,
        Err(e) => return error_response(e, None),
    };
    let query = match query(&request, kind, id, context.company().clone()) {
        Ok(v) => v,
        Err(e) => return error_response(e, None),
    };
    let (actor, use_case, _) = services.scope(context);
    match use_case.read(&actor, query).await {
        Ok(v) => success(v, 200),
        Err(e) => error_response(e, None),
    }
}
pub async fn orders(s: Inject<Services>, r: Request) -> Response {
    read(s, r, ReadKind::Orders, None).await
}
pub async fn order(s: Inject<Services>, Params(id): Params<String>, r: Request) -> Response {
    read(s, r, ReadKind::Order, Some(id)).await
}
pub async fn choices(s: Inject<Services>, r: Request) -> Response {
    read(s, r, ReadKind::Choices, None).await
}
pub async fn receipts(s: Inject<Services>, r: Request) -> Response {
    read(s, r, ReadKind::Receipts, None).await
}
pub async fn receipt(s: Inject<Services>, Params(id): Params<String>, r: Request) -> Response {
    read(s, r, ReadKind::Receipt, Some(id)).await
}
pub async fn history(s: Inject<Services>, Params(id): Params<String>, r: Request) -> Response {
    read(s, r, ReadKind::History, Some(id)).await
}
pub async fn request_status(
    s: Inject<Services>,
    Params(id): Params<String>,
    r: Request,
) -> Response {
    read(s, r, ReadKind::Request, Some(id)).await
}
async fn command(services: Inject<Services>, request: Request, writing: bool) -> Response {
    let context = match context(&request) {
        Ok(v) => v,
        Err(e) => return error_response(e, None),
    };
    let command = match request
        .extension::<VerifiedBody>()
        .and_then(|b| serde_json::from_slice::<Command>(&b.0).ok())
    {
        Some(v) => v,
        None => {
            return error_response(
                Failure::invalid("body", "Format atau kolom penerimaan tidak sesuai."),
                None,
            );
        }
    };
    let request_id = command.request.clone();
    let (actor, use_case, today) = services.scope(context);
    if writing {
        match use_case.apply(&actor, command, today).await {
            Ok(v) => {
                let status = if v.replayed { 200 } else { 201 };
                success(v, status)
            }
            Err(e) => error_response(e, Some(&request_id)),
        }
    } else {
        match use_case.preview(&actor, command, today).await {
            Ok(v) => success(v, 200),
            Err(e) => error_response(e, Some(&request_id)),
        }
    }
}
pub async fn preview(s: Inject<Services>, r: Request) -> Response {
    command(s, r, false).await
}
pub async fn apply(s: Inject<Services>, r: Request) -> Response {
    command(s, r, true).await
}
