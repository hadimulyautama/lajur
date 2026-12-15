use crate::business::models::Failure;
use serde::{
    Deserialize, Deserializer,
    de::{Error as _, MapAccess, Visitor},
};
use std::{collections::BTreeMap, env, path::PathBuf, sync::Arc};

// Explicit, non-default owned-fixture contract. Deployment never enables it.
#[cfg(feature = "owned-native-qa")]
pub mod owned_fixture;

pub struct Database {
    #[cfg(test)]
    pub(crate) block_connections_in_unit_tests: bool,
    pub host: String,
    pub name: String,
    pub ca: PathBuf,
    passwords: BTreeMap<String, String>,
}
fn unavailable() -> Failure {
    Failure {
        code: "unavailable",
        field: String::new(),
        message: "Konfigurasi layanan belum tersedia.",
    }
}
struct Passwords(BTreeMap<String, String>);
impl<'de> Deserialize<'de> for Passwords {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct Unique;
        impl<'de> Visitor<'de> for Unique {
            type Value = Passwords;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("a unique credential mapping")
            }
            fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
                let mut values = BTreeMap::new();
                while let Some((key, value)) = map.next_entry::<String, String>()? {
                    if values.len() >= 1000 || values.insert(key, value).is_some() {
                        return Err(M::Error::custom("invalid credential mapping"));
                    }
                }
                Ok(Passwords(values))
            }
        }
        deserializer.deserialize_map(Unique)
    }
}
fn token(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 63
        && s.bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
        && s.as_bytes()[0].is_ascii_lowercase()
}
fn private_host(s: &str) -> bool {
    s.strip_suffix(".railway.internal").is_some_and(|p| {
        !p.is_empty()
            && p.len() <= 63
            && p.bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
            && p.as_bytes()[0] != b'-'
            && p.as_bytes()[p.len() - 1] != b'-'
    })
}
impl Database {
    pub fn load() -> Result<Arc<Self>, Failure> {
        // new_without_pgpass still reads libpq PG* variables. The child
        // launcher must remove them; fail closed rather than inherit hostaddr,
        // client certificates, options or an unintended endpoint.
        if env::vars_os().any(|(name, _)| name.to_str().is_some_and(|s| s.starts_with("PG"))) {
            return Err(unavailable());
        }
        let get = |name| env::var(name).map_err(|_| unavailable());
        let host = get("LAJUR_DB_HOST")?;
        let name = get("LAJUR_DB_NAME")?;
        let ca = PathBuf::from(get("LAJUR_DB_CA")?);
        let dedicated = env::var("RAILWAY_PROJECT_ID").ok().as_deref()
            == Some("5518c07b-e1c9-4876-ae5c-89ac304ca476")
            && env::var("RAILWAY_ENVIRONMENT_ID").ok().as_deref()
                == Some("d88245f4-e0cc-4040-83ea-4ea6406ff50b")
            && env::var("LAJUR_DB_SERVICE_ID").ok().as_deref()
                == Some("83038144-9a2f-47f7-9644-7346cea62ea6");
        Self::from_values(host, name, ca, get("LAJUR_ROLE_PASSWORDS_JSON")?, dedicated)
    }
    pub(crate) fn from_values(
        host: String,
        name: String,
        ca: PathBuf,
        credentials: String,
        dedicated: bool,
    ) -> Result<Arc<Self>, Failure> {
        if !private_host(&host)
            || !token(&name)
            || ["template0", "template1"].contains(&name.as_str())
            || (name == "postgres" && !dedicated)
            || !ca.is_absolute()
            || !ca.is_file()
        {
            return Err(unavailable());
        }
        let Passwords(passwords) = serde_json::from_str(&credentials).map_err(|_| unavailable())?;
        if passwords.is_empty()
            || passwords.iter().any(|(k, v)| {
                !k.starts_with("lajur_")
                    || !token(k)
                    || v.is_empty()
                    || v.chars().any(|c| ['\0', '\r', '\n'].contains(&c))
            })
        {
            return Err(unavailable());
        }
        Ok(Arc::new(Self {
            #[cfg(test)]
            block_connections_in_unit_tests: true,
            host,
            name,
            ca,
            passwords,
        }))
    }
    pub fn password(&self, principal: &str) -> Result<&str, Failure> {
        self.passwords
            .get(principal)
            .map(String::as_str)
            .ok_or_else(unavailable)
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn credentials_reject_duplicate_keys_without_echoing_values() {
        assert!(
            serde_json::from_str::<Passwords>(
                r#"{"lajur_a":"public-test-a","lajur_a":"public-test-b"}"#
            )
            .is_err()
        );
        assert!(serde_json::from_str::<Passwords>(r#"{"lajur_a":"public-test-a"}"#).is_ok());
    }
}
