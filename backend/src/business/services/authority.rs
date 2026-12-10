//! Shared company/actor boundary. Source rules and final database authorization
//! remain in each typed use case/adapter and canonical writer.
use crate::business::models::{Actor, Failure, Id};

pub fn require_company_admin(actor: &Actor, company: &Id) -> Result<(), Failure> {
    if !actor.company_admin || &actor.company != company {
        return Err(Failure::forbidden());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id(n:u8)->Id { Id::parse(&format!("00000000-0000-4000-8000-{n:012}"), "id").unwrap() }
    #[test]
    fn only_the_current_company_admin_is_accepted() {
        for admin in [false,true] {
            for same_company in [false,true] {
                let actor=Actor{id:id(1),company:id(2),company_admin:admin};
                let target=if same_company{id(2)}else{id(3)};
                let result=require_company_admin(&actor,&target);
                assert_eq!(result.is_ok(),admin && same_company);
                if let Err(error)=result { assert_eq!(error.code,"forbidden"); }
            }
        }
    }
}
