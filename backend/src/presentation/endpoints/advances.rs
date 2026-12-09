use crate::presentation::controllers::advances as c;
use laravel::routing::Router;
pub fn register(r:&mut Router){
 const B:&str="/v1/purchasing/advances";
 r.get(&format!("{B}/orders/{{id}}"),c::order);
 r.get(&format!("{B}/orders/{{id}}/documents"),c::documents);
 r.get(&format!("{B}/orders/{{id}}/invoices"),c::invoices);
 r.get(&format!("{B}/invoices/{{id}}"),c::invoice);
 r.get(&format!("{B}/choices"),c::choices);
 r.get(&format!("{B}/documents/{{id}}"),c::detail);
 r.get(&format!("{B}/documents/{{id}}/history"),c::history);
 r.get(&format!("{B}/requests/{{id}}"),c::request_status);
 r.post(&format!("{B}/preview"),c::preview);
 r.post(&format!("{B}/commands"),c::apply);
 r.post(&format!("{B}/cancel-request"),c::cancel);
}
