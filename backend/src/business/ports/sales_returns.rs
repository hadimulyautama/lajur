use super::Operation;
use crate::business::models::{Actor,sales_returns::{Applied,Preview,ReadReply,Validated,ValidatedRead}};
/// One canonical transaction, including source/order/stock locks and deferred
/// proof. A successful operation is returned only after commit is acknowledged.
pub trait SalesReturnsRepository:Send+Sync {
    fn preview<'a>(&'a self,actor:&'a Actor,command:&'a Validated)->Operation<'a,Preview>;
    fn apply<'a>(&'a self,actor:&'a Actor,command:&'a Validated)->Operation<'a,Applied>;
    /// Read-only proof of the exact pending intent; never invoke the writer.
    fn status<'a>(&'a self,actor:&'a Actor,command:&'a Validated)->Operation<'a,Applied>;
    fn read<'a>(&'a self,actor:&'a Actor,query:&'a ValidatedRead)->Operation<'a,ReadReply>;
}
