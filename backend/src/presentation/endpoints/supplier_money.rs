//! Private signed routes; public ingress remains gated until the combined release.
use crate::presentation::controllers::supplier_money as c;
use laravel::routing::Router;
pub fn register(r:&mut Router) {
 const B:&str="/v1/purchasing/supplier-money";
 r.get(&format!("{B}/purchase-policy"),c::purchase_policy);
 r.get(&format!("{B}/purchase-policy/requests/{{id}}"),c::purchase_policy_status);
 r.get(&format!("{B}/advances"),c::advances);r.get(&format!("{B}/invoices"),c::invoices);
 r.get(&format!("{B}/direct-goods-advances"),c::direct_goods_advances);
 r.get(&format!("{B}/purchase-defaults"),c::purchase_defaults);
 r.get(&format!("{B}/supplier-credit-default"),c::supplier_credit_default);
 r.get(&format!("{B}/suppliers"),c::suppliers);r.get(&format!("{B}/accounts"),c::accounts);
 r.get(&format!("{B}/documents"),c::documents);r.get(&format!("{B}/documents/{{id}}"),c::detail);
 r.get(&format!("{B}/documents/{{id}}/history"),c::history);r.get(&format!("{B}/requests/{{id}}"),c::request_status);
 r.post(&format!("{B}/preview"),c::preview);r.post(&format!("{B}/commands"),c::apply);r.post(&format!("{B}/cancel-request"),c::cancel);
}
