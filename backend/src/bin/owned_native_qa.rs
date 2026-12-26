//! Non-deployed owned-fixture launcher. Same router, channel and SQLx DAO.
use app::{bootstrap, config::owned_fixture, presentation::middleware::internal::Verifier};
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use std::{env, sync::Arc};
#[tokio::main(flavor = "current_thread")]
async fn main() {
    let settings = || -> Result<_, ()> {
        let key: [u8;32] = URL_SAFE_NO_PAD.decode(env::var("LAJUR_INTERNAL_KEY").map_err(|_| ())?).map_err(|_| ())?.try_into().map_err(|_| ())?;
        let verifier = Arc::new(Verifier::new(key, env::var("LAJUR_INTERNAL_BOOT").map_err(|_| ())?).map_err(|_| ())?);
        Ok((owned_fixture::load().map_err(|_| ())?, verifier))
    };
    let (database, verifier) = match settings() { Ok(v)=>v, Err(())=>{
        eprintln!("Owned TLS fixture configuration rejected."); std::process::exit(1)
    }};
    if bootstrap::configure(database, verifier).create().serve(("127.0.0.1",4099)).await.is_err() {
        eprintln!("Owned TLS fixture API stopped."); std::process::exit(1)
    }
}
