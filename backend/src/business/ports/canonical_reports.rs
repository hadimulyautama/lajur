use super::Operation;
use crate::business::models::{Actor,canonical_reports::{Query,Snapshot}};
pub trait ReportsRepository:Send+Sync{fn snapshot<'a>(&'a self,actor:&'a Actor,query:&'a Query)->Operation<'a,Snapshot>;}
