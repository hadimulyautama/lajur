use super::internal::{BODY_LIMIT, Rejected, Verifier};
use crate::business::models::Failure;
use crate::presentation::controllers::receiving::error_response;
use axum::body::{Body, Bytes, to_bytes};
use laravel::http::{Middleware, Next, Request, Response};
use std::sync::Arc;
#[derive(Clone)]
pub struct VerifiedBody(pub Bytes);
pub struct Gate {
    verifier: Arc<Verifier>,
}
impl Gate {
    pub fn new(verifier: Arc<Verifier>) -> Self {
        Self { verifier }
    }
}
fn rejected(error: Rejected) -> Response {
    error_response(
        Failure {
            code: if matches!(error, Rejected::Clock | Rejected::Capacity) {
                "unavailable"
            } else {
                "forbidden"
            },
            field: String::new(),
            message: "Kanal permintaan internal belum dapat diverifikasi.",
        },
        None,
    )
}
impl Middleware for Gate {
    async fn handle(&self, request: Request, next: Next) -> laravel::Result<Response> {
        // The capability binds the exact origin-form path/query, not an
        // application-generated absolute URL. Preserve encoded bytes; never
        // decode/re-encode '+' or '%2B' before checking the MAC-bound hash.
        let target = request
            .uri()
            .path_and_query()
            .map(|v| v.as_str())
            .unwrap_or("/")
            .to_owned();
        let method = request.method().as_str().to_owned();
        let raw = request.into_http();
        let (parts, body) = raw.into_parts();
        let headers = &parts.headers;
        let all = headers.get_all("authorization");
        let mut values = all.iter();
        let authorization = match (values.next(), values.next()) {
            (Some(v), None) => v.to_str().ok(),
            _ => None,
        };
        let header = match authorization {
            Some(value) => match self.verifier.header(value) {
                Ok(header) => header,
                Err(error) => return Ok(rejected(error)),
            },
            None => return Ok(rejected(Rejected::Invalid)),
        };
        if headers.contains_key("content-encoding") {
            return Ok(rejected(Rejected::Invalid));
        }
        let content_type = headers
            .get("content-type")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("")
            .to_owned();
        let bytes = match to_bytes(body, BODY_LIMIT).await {
            Ok(bytes) => bytes,
            Err(_) => {
                return Ok(error_response(
                    Failure {
                        code: "validation",
                        field: "body".into(),
                        message: "Formulir melebihi batas penerimaan.",
                    },
                    None,
                )
                .with_status(413));
            }
        };
        let context = match self
            .verifier
            .body(header, &method, &target, &bytes, &content_type)
        {
            Ok(context) => context,
            Err(error) => return Ok(rejected(error)),
        };
        let mut raw = axum::http::Request::from_parts(parts, Body::from(bytes.clone()));
        // Arc identity is private and immutable; no actor/company from the DTO
        // can replace this request-local verified context.
        raw.extensions_mut().insert(Arc::new(context));
        raw.extensions_mut().insert(VerifiedBody(bytes));
        Ok(next.run(Request::from_http(raw)).await)
    }
}
