//! Signed internal routes. Public ingress remains closed until the package seal.
use crate::presentation::controllers::sales_returns as c;
use laravel::routing::Router;
pub fn register(r:&mut Router){
 const B:&str="/v1/sales/returns";
 r.get(&format!("{B}/documents"),c::documents);
 r.get(&format!("{B}/documents/{{id}}"),c::document);
 r.get(&format!("{B}/documents/{{id}}/history"),c::history);
 r.get(&format!("{B}/sources"),c::sources);
 r.get(&format!("{B}/sources/{{id}}"),c::source);
 r.get(&format!("{B}/choices"),c::choices);
 r.post(&format!("{B}/requests/status"),c::request_status);
 r.post(&format!("{B}/preview"),c::preview);
 r.post(&format!("{B}/commands"),c::apply);
}
