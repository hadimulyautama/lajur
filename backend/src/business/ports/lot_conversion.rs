//! The repository owns one canonical transaction, locks, source snapshots,
//! unit ratios, operational allocation totals and FIFO/AVERAGE book posting.
use super::Operation;
use crate::business::models::{Actor,advances::Outcome,purchasing::Applied,
    lot_conversion::{Preview,ReadReply,Validated,ValidatedRead,ValidatedAvailability,AvailabilityReply}};
pub trait LotConversionRepository: Send + Sync {
    fn preview<'a>(&'a self,actor:&'a Actor,command:&'a Validated)->Operation<'a,Preview>;
    fn apply<'a>(&'a self,actor:&'a Actor,command:&'a Validated)->Operation<'a,Applied>;
    fn cancel<'a>(&'a self,actor:&'a Actor,command:&'a Validated)->Operation<'a,Outcome>;
    fn read<'a>(&'a self,actor:&'a Actor,query:&'a ValidatedRead)->Operation<'a,ReadReply>;
    fn availability<'a>(&'a self,actor:&'a Actor,query:&'a ValidatedAvailability)->Operation<'a,AvailabilityReply>;
}
