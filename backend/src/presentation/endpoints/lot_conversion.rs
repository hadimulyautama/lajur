//! Signed internal API; public staff bootstrap remains on the established ingress.
use crate::presentation::controllers::lot_conversion as c;
use laravel::routing::Router;
pub fn register(r:&mut Router) {
    const B:&str="/v1/inventory/lot-conversions";
    r.get(&format!("{B}/availability"),c::availability);r.get(&format!("{B}/available-lots"),c::available_lots);
    r.get(&format!("{B}/lots"),c::lots);r.get(&format!("{B}/warehouses"),c::warehouses);
    r.get(&format!("{B}/products"),c::products);r.get(&format!("{B}/accounts"),c::accounts);
    r.get(&format!("{B}/formulas"),c::formulas);r.get(&format!("{B}/formulas/{{id}}"),c::formula);
    r.get(&format!("{B}/documents"),c::documents);r.get(&format!("{B}/documents/{{id}}"),c::detail);
    r.get(&format!("{B}/documents/{{id}}/history"),c::history);r.get(&format!("{B}/requests/{{id}}"),c::request_status);
    r.get(&format!("{B}/documents/{{id}}/lots"),c::correction_lots);
    r.post(&format!("{B}/preview"),c::preview);r.post(&format!("{B}/apply"),c::apply);r.post(&format!("{B}/cancel"),c::cancel);
}
