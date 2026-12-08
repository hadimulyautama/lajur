//! The launcher provides a fresh key/boot for this paired loopback process.
//! This binary never migrates data or starts accounting schedulers.
use app::{bootstrap, config::Database, presentation::middleware::internal::Verifier};
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use std::{env, sync::Arc};
#[tokio::main(flavor = "current_thread")]
async fn main() {
    let settings = || -> Result<_, ()> {
        let encoded = env::var("LAJUR_INTERNAL_KEY").map_err(|_| ())?;
        let decoded = URL_SAFE_NO_PAD.decode(encoded).map_err(|_| ())?;
        let key: [u8; 32] = decoded.try_into().map_err(|_| ())?;
        let boot = env::var("LAJUR_INTERNAL_BOOT").map_err(|_| ())?;
        let port = env::var("LAJUR_RECEIVING_INTERNAL_PORT")
            .map_err(|_| ())?
            .parse::<u16>()
            .map_err(|_| ())?;
        if port == 0 {
            return Err(());
        }
        let database = Database::load().map_err(|_| ())?;
        let verifier = Arc::new(Verifier::new(key, boot).map_err(|_| ())?);
        Ok((port, database, verifier))
    };
    let (port, database, verifier) = match settings() {
        Ok(v) => v,
        Err(()) => {
            eprintln!("Lajur API configuration unavailable.");
            std::process::exit(1)
        }
    };
    let result = bootstrap::configure(database, verifier)
        .create()
        .serve(("127.0.0.1", port))
        .await;
    if result.is_err() {
        eprintln!("Lajur API stopped before readiness or completion.");
        std::process::exit(1);
    }
}
