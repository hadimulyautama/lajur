use super::Operation;
use crate::business::models::{Actor,Id,period_control::*};
pub trait PeriodRepository:Send+Sync {
 fn state<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,State>;
 fn list<'a>(&'a self,a:&'a Actor,page:u32,size:u32)->Operation<'a,Page<State>>;
 fn history<'a>(&'a self,a:&'a Actor,id:&'a Id,page:u32,size:u32)->Operation<'a,Page<Event>>;
 fn preview<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Readiness>;
 fn apply<'a>(&'a self,a:&'a Actor,p:&'a Validated)->Operation<'a,Applied>;
}
