//! Approved QA-only loopback profile; does not relax the deployment parser.
//! Built only into the separately named, non-deployed owned-fixture binary.
use super::{Database, Passwords, token, unavailable};
use crate::business::models::Failure;
use serde::Deserialize;
use std::{env, fs, os::unix::fs::MetadataExt, path::{Path, PathBuf}, sync::Arc};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    version: u8,
    repository: String,
    run_id: String,
    run_attempt: String,
    candidate: String,
    fixture_id: String,
    ca: PathBuf,
    credentials_json: String,
}
fn private_file(path: &Path, uid: u32) -> bool {
    fs::symlink_metadata(path).is_ok_and(|m| m.is_file() && m.uid() == uid && m.mode() & 0o777 == 0o600)
}
pub fn load() -> Result<Arc<Database>, Failure> {
    // Real owned Actions identity is checked on the host before creating the
    // manifest, then matched here. No Railway identity or PG* override is used.
    if cfg!(test) || env::vars_os().any(|(k, _)| k.to_str().is_some_and(|s|
        s.starts_with("PG") || s.starts_with("RAILWAY_") || s.starts_with("LAJUR_DB_") || s == "LAJUR_ROLE_PASSWORDS_JSON")) {
        return Err(unavailable());
    }
    let get = |k| env::var(k).map_err(|_| unavailable());
    if get("GITHUB_ACTIONS")? != "true" || get("RUNNER_ENVIRONMENT")? != "github-hosted"
        || get("GITHUB_EVENT_NAME")? != "push" || get("GITHUB_REF")? != "refs/heads/diag/source120-owned-tls"
        || get("GITHUB_REPOSITORY")? != "hadimulyautama/lajur"
        || get("LAJUR_NATIVE_SCOPE")? != "OWNED_ACTIONS_TLS_ONLY" { return Err(unavailable()); }
    let path = PathBuf::from(get("LAJUR_OWNED_TLS_MANIFEST")?);
    let uid = fs::metadata("/proc/self").map_err(|_| unavailable())?.uid();
    let parent = path.parent().ok_or_else(unavailable)?;
    let dir = fs::symlink_metadata(parent).map_err(|_| unavailable())?;
    if uid == 0 || !path.is_absolute() || !private_file(&path, uid)
        || !dir.is_dir() || dir.uid() != uid || dir.mode() & 0o777 != 0o700
        || fs::canonicalize(parent).map_err(|_| unavailable())? != parent
        || fs::metadata(&path).map_err(|_| unavailable())?.len() > 262144 { return Err(unavailable()); }
    let m: Manifest = serde_json::from_slice(&fs::read(&path).map_err(|_| unavailable())?).map_err(|_| unavailable())?;
    let numeric = |s: &str| !s.is_empty() && s.len() <= 24 && s.bytes().all(|b| b.is_ascii_digit());
    if m.version != 1 || m.repository != get("GITHUB_REPOSITORY")?
        || !numeric(&m.run_id) || m.run_id != get("GITHUB_RUN_ID")?
        || !numeric(&m.run_attempt) || m.run_attempt != get("GITHUB_RUN_ATTEMPT")?
        || m.candidate.len() != 40 || !m.candidate.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        || m.candidate != get("GITHUB_SHA")? || m.candidate != get("CANDIDATE_SHA")?
        || m.fixture_id != format!("lajur-tls120-{}-{}", m.run_id, m.run_attempt)
        || m.ca.parent() != Some(parent) || !private_file(&m.ca, uid) { return Err(unavailable()); }
    let Passwords(passwords) = serde_json::from_str(&m.credentials_json).map_err(|_| unavailable())?;
    if passwords.is_empty() || passwords.iter().any(|(k,v)| !k.starts_with("lajur_") || !token(k)
        || v.is_empty() || v.chars().any(|c| ['\0','\r','\n'].contains(&c))) { return Err(unavailable()); }
    Ok(Arc::new(Database {
        #[cfg(test)]
        block_connections_in_unit_tests: true,
        host: "localhost".into(), name: "postgres".into(), ca: m.ca, passwords,
    }))
}
