//! Company period control. No date, ledger or evaluator is accepted from a command.
use super::Id;
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum Action {Close,Reopen}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Command {pub company_id:Id,pub period_id:Id,pub request_id:Id,pub action:Action,pub expected_revision:u32,pub reason:String,pub closed_event_id:Option<Id>}
#[derive(Clone,Debug)]
pub struct Validated(pub(crate) Command);
impl Validated {pub fn command(&self)->&Command{&self.0}}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct State {pub period_id:Id,pub company_id:Id,pub start:String,pub end:String,pub open:bool,pub revision:u32,pub closed_event_id:Option<Id>,pub legacy_observation:bool,pub timezone:String}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum EventKind {Baseline,Close,Reopen}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Event {pub event_id:Id,pub period_id:Id,pub request_id:Option<Id>,pub revision:u32,pub kind:EventKind,pub previous_event_id:Option<Id>,pub before_open:bool,pub after_open:bool,pub start:String,pub end:String,pub observed_actor_id:Id,pub reason:String,pub source_close_id:Option<Id>,pub active_close_id:Option<Id>,pub evaluation_fingerprint:String,pub evaluated_at:String,pub recorded_at:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Applied {pub receipt:Event,pub current:State,pub replayed:bool}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Page<T> {pub page:u32,pub per_page:u32,pub total:u64,pub rows:Vec<T>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Readiness {pub current:State,pub snapshot:super::closing_preview::Snapshot}
