use super::Operation;
use crate::business::models::{
    Actor, Id,
    expenses::{Expense, ExpenseQuery, Payees, Prepaid, PrepaidQuery, Schedule, ScheduleQuery},
    reads::Snapshot,
};
pub trait ExpensesRepository: Send + Sync {
    fn documents<'a>(&'a self, actor: &'a Actor, query: &'a ExpenseQuery) -> Operation<'a, Snapshot<Expense>>;
    fn schedules<'a>(&'a self, actor: &'a Actor, query: &'a ScheduleQuery) -> Operation<'a, Snapshot<Schedule>>;
    fn prepaid<'a>(&'a self, actor: &'a Actor, query: &'a PrepaidQuery) -> Operation<'a, Snapshot<Prepaid>>;
    fn payees<'a>(&'a self, actor: &'a Actor, selected: Option<&'a Id>) -> Operation<'a, Payees>;
}
