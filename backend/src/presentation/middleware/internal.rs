//! Private loopback hop authentication. No browser session or tenant headers are
//! trusted here. The DB DAO must still verify the genuine principal in its tx.
use crate::business::models::Id;
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use hmac::{Hmac, Mac};
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap,
    sync::{Arc, Mutex},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

const DOMAIN: &[u8] = b"lajur-internal/v1.";
pub const AUDIENCE: &str = "lajur/penerimaan-po/v1";
pub const BODY_LIMIT: usize = 262_144;
const HEADER_LIMIT: usize = 2048;
const TTL_MS: i64 = 15_000;
const SKEW_MS: i64 = 2_000;
// Includes both allowed clock offsets and one millisecond of floor rounding.
const NONCE_RETENTION: Duration = Duration::from_millis((TTL_MS + 4 * SKEW_MS + 1) as u64);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Rejected {
    Invalid,
    Expired,
    Capacity,
    Clock,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Claims {
    v: u8,
    aud: String,
    boot_id: String,
    nonce: String,
    iat_ms: i64,
    exp_ms: i64,
    actor: String,
    company: String,
    principal: String,
    principal_oid: u32,
    method: String,
    target_sha256: String,
    body_sha256: String,
    content_type: String,
    request_id: String,
}
pub struct AuthenticatedHeader {
    claims: Claims,
    issuer: Arc<()>,
}
pub struct VerifiedContext {
    actor: Id,
    company: Id,
    principal: String,
    principal_oid: u32,
    request_trace: Id,
    exp_ms: i64,
    issuer: Arc<()>,
}
impl VerifiedContext {
    pub fn actor(&self) -> &Id {
        &self.actor
    }
    pub fn company(&self) -> &Id {
        &self.company
    }
    pub fn principal(&self) -> &str {
        &self.principal
    }
    pub fn principal_oid(&self) -> u32 {
        self.principal_oid
    }
    pub fn request_trace(&self) -> &Id {
        &self.request_trace
    }
}
pub struct Verifier {
    issuer: Arc<()>,
    key: [u8; 32],
    boot_id: String,
    started_wall_ms: i64,
    started: Instant,
    capacity: usize,
    seen: Mutex<HashMap<String, Instant>>,
}
fn digest(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}
fn hex64(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn lower_hex(value: &str, length: usize) -> bool {
    value.len() == length
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn nonce(value: &str) -> bool {
    URL_SAFE_NO_PAD
        .decode(value)
        .ok()
        .is_some_and(|v| v.len() == 16 && URL_SAFE_NO_PAD.encode(v) == value)
}
fn principal(value: &str) -> bool {
    value.strip_prefix("lajur_").is_some_and(|s| {
        !s.is_empty()
            && s.len() <= 55
            && s.bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
    }) && !value.starts_with("lajur_sistem_")
        && ![
            "lajur_pilot_owner",
            "lajur_pilot_identity",
            "lajur_automation_executor",
        ]
        .contains(&value)
}
fn clock_ms() -> Result<i64, Rejected> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .ok()
        .and_then(|d| i64::try_from(d.as_millis()).ok())
        .ok_or(Rejected::Clock)
}
impl Verifier {
    pub fn new(key: [u8; 32], boot_id: String) -> Result<Self, Rejected> {
        Self::at(key, boot_id, clock_ms()?, Instant::now(), 4096)
    }
    fn at(
        key: [u8; 32],
        boot_id: String,
        now_ms: i64,
        at: Instant,
        capacity: usize,
    ) -> Result<Self, Rejected> {
        if !lower_hex(&boot_id, 32) || now_ms < 0 || capacity == 0 || capacity > 4096 {
            return Err(Rejected::Invalid);
        }
        Ok(Self {
            issuer: Arc::new(()),
            key,
            boot_id,
            started_wall_ms: now_ms,
            started: at,
            capacity,
            seen: Mutex::new(HashMap::new()),
        })
    }
    fn check_clock(&self, now_ms: i64, at: Instant) -> Result<(), Rejected> {
        let elapsed = at
            .checked_duration_since(self.started)
            .ok_or(Rejected::Clock)?;
        let expected = self
            .started_wall_ms
            .checked_add(i64::try_from(elapsed.as_millis()).map_err(|_| Rejected::Clock)?)
            .ok_or(Rejected::Clock)?;
        if now_ms.abs_diff(expected) > SKEW_MS as u64 {
            return Err(Rejected::Clock);
        }
        Ok(())
    }
    fn time(&self, claims: &Claims, now_ms: i64, at: Instant) -> Result<(), Rejected> {
        self.check_clock(now_ms, at)?;
        if claims.iat_ms < 0
            || claims.exp_ms <= claims.iat_ms
            || claims
                .exp_ms
                .checked_sub(claims.iat_ms)
                .ok_or(Rejected::Invalid)?
                > TTL_MS
            || claims.iat_ms > now_ms.saturating_add(SKEW_MS)
        {
            return Err(Rejected::Invalid);
        }
        if now_ms > claims.exp_ms.saturating_add(SKEW_MS) {
            return Err(Rejected::Expired);
        }
        Ok(())
    }
    /// Validate shape and constant-time MAC before allocating a bounded body.
    pub fn header(&self, authorization: &str) -> Result<AuthenticatedHeader, Rejected> {
        self.header_at(authorization, clock_ms()?, Instant::now())
    }
    fn header_at(
        &self,
        authorization: &str,
        now_ms: i64,
        at: Instant,
    ) -> Result<AuthenticatedHeader, Rejected> {
        if authorization.len() > HEADER_LIMIT || !authorization.is_ascii() {
            return Err(Rejected::Invalid);
        }
        let token = authorization
            .strip_prefix("LajurInternal v1.")
            .ok_or(Rejected::Invalid)?;
        let mut parts = token.split('.');
        let payload = parts.next().ok_or(Rejected::Invalid)?;
        let signature = parts.next().ok_or(Rejected::Invalid)?;
        if parts.next().is_some() {
            return Err(Rejected::Invalid);
        }
        let mac = URL_SAFE_NO_PAD
            .decode(signature)
            .map_err(|_| Rejected::Invalid)?;
        if mac.len() != 32 {
            return Err(Rejected::Invalid);
        }
        let mut verifier =
            Hmac::<Sha256>::new_from_slice(&self.key).map_err(|_| Rejected::Invalid)?;
        verifier.update(DOMAIN);
        verifier.update(payload.as_bytes());
        verifier.verify_slice(&mac).map_err(|_| Rejected::Invalid)?;
        let bytes = URL_SAFE_NO_PAD
            .decode(payload)
            .map_err(|_| Rejected::Invalid)?;
        if URL_SAFE_NO_PAD.encode(&bytes) != payload {
            return Err(Rejected::Invalid);
        }
        let claims: Claims = serde_json::from_slice(&bytes).map_err(|_| Rejected::Invalid)?;
        if claims.v != 1
            || claims.aud != AUDIENCE
            || claims.boot_id != self.boot_id
            || !nonce(&claims.nonce)
            || !principal(&claims.principal)
            || claims.principal_oid == 0
            || Id::parse(&claims.actor, "actor").is_err()
            || Id::parse(&claims.company, "company").is_err()
            || Id::parse(&claims.request_id, "request_id").is_err()
            || !hex64(&claims.target_sha256)
            || !hex64(&claims.body_sha256)
            || !["GET", "POST"].contains(&claims.method.as_str())
            || (claims.method == "GET" && !claims.content_type.is_empty())
            || (claims.method == "POST" && claims.content_type != "application/json")
        {
            return Err(Rejected::Invalid);
        }
        self.time(&claims, now_ms, at)?;
        Ok(AuthenticatedHeader {
            claims,
            issuer: Arc::clone(&self.issuer),
        })
    }
    pub fn body(
        &self,
        header: AuthenticatedHeader,
        method: &str,
        target: &str,
        body: &[u8],
        content_type: &str,
    ) -> Result<VerifiedContext, Rejected> {
        self.body_at(
            header,
            method,
            target,
            body,
            content_type,
            clock_ms()?,
            Instant::now(),
        )
    }
    fn body_at(
        &self,
        header: AuthenticatedHeader,
        method: &str,
        target: &str,
        body: &[u8],
        content_type: &str,
        now_ms: i64,
        at: Instant,
    ) -> Result<VerifiedContext, Rejected> {
        if !Arc::ptr_eq(&header.issuer, &self.issuer) {
            return Err(Rejected::Invalid);
        }
        let c = header.claims;
        if c.boot_id != self.boot_id {
            return Err(Rejected::Invalid);
        }
        self.time(&c, now_ms, at)?;
        if body.len() > BODY_LIMIT
            || !target.starts_with('/')
            || target.starts_with("//")
            || !target.is_ascii()
            || target.ends_with('?')
            || target.contains('#')
            || target.bytes().any(|b| b <= 32 || b == 127)
            || method != c.method
            || content_type != c.content_type
            || digest(target.as_bytes()) != c.target_sha256
            || digest(body) != c.body_sha256
            || (method == "GET" && !body.is_empty())
        {
            return Err(Rejected::Invalid);
        }
        let mut seen = self.seen.lock().map_err(|_| Rejected::Capacity)?;
        seen.retain(|_, deadline| *deadline >= at);
        if seen.contains_key(&c.nonce) {
            return Err(Rejected::Invalid);
        }
        if seen.len() >= self.capacity {
            return Err(Rejected::Capacity);
        }
        seen.insert(c.nonce, at + NONCE_RETENTION);
        Ok(VerifiedContext {
            actor: Id::parse(&c.actor, "actor").map_err(|_| Rejected::Invalid)?,
            company: Id::parse(&c.company, "company").map_err(|_| Rejected::Invalid)?,
            principal: c.principal,
            principal_oid: c.principal_oid,
            request_trace: Id::parse(&c.request_id, "request_id").map_err(|_| Rejected::Invalid)?,
            exp_ms: c.exp_ms,
            issuer: Arc::clone(&self.issuer),
        })
    }
    /// Recheck just before beginning DB work after an acquire/queue wait.
    pub fn check_start(&self, context: &VerifiedContext) -> Result<(), Rejected> {
        if !Arc::ptr_eq(&context.issuer, &self.issuer) {
            return Err(Rejected::Invalid);
        }
        let now = clock_ms()?;
        self.check_clock(now, Instant::now())?;
        if now > context.exp_ms.saturating_add(SKEW_MS) {
            return Err(Rejected::Expired);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;
    fn vector() -> Value {
        serde_json::from_str(include_str!("../../../tests/fixtures/internal-v1.json")).unwrap()
    }
    fn key() -> [u8; 32] {
        std::array::from_fn(|i| i as u8)
    }
    fn setup(capacity: usize) -> (Verifier, Value, Instant) {
        let v = vector();
        let at = Instant::now();
        (
            Verifier::at(
                key(),
                v["envelope"]["boot_id"].as_str().unwrap().into(),
                v["envelope"]["iat_ms"].as_i64().unwrap(),
                at,
                capacity,
            )
            .unwrap(),
            v,
            at,
        )
    }
    fn token(value: &Value) -> String {
        let payload = URL_SAFE_NO_PAD.encode(serde_json::to_vec(value).unwrap());
        sign_bytes(&payload)
    }
    fn sign_bytes(payload: &str) -> String {
        let mut h = Hmac::<Sha256>::new_from_slice(&key()).unwrap();
        h.update(DOMAIN);
        h.update(payload.as_bytes());
        format!(
            "LajurInternal v1.{payload}.{}",
            URL_SAFE_NO_PAD.encode(h.finalize().into_bytes())
        )
    }
    fn body() -> Vec<u8> {
        r#"{"contoh":"uji €"}"#.as_bytes().to_vec()
    }
    fn verify(
        v: &Verifier,
        source: &Value,
        at: Instant,
        token: &str,
    ) -> Result<VerifiedContext, Rejected> {
        let now = source["envelope"]["iat_ms"].as_i64().unwrap();
        let header = v.header_at(token, now, at)?;
        v.body_at(
            header,
            "POST",
            source["target_origin_form"].as_str().unwrap(),
            &body(),
            "application/json",
            now,
            at,
        )
    }
    #[test]
    fn accepts_python_public_utf8_encoded_query_vector_once() {
        let (v, s, at) = setup(4);
        let t = s["authorization"].as_str().unwrap();
        let context = verify(&v, &s, at, t).unwrap();
        assert_eq!(context.principal(), "lajur_test_actor");
        assert!(matches!(verify(&v, &s, at, t), Err(Rejected::Invalid)));
    }
    #[test]
    fn tamper_method_path_bytes_and_content_type_do_not_consume_nonce() {
        let (v, s, at) = setup(4);
        let t = s["authorization"].as_str().unwrap();
        let now = s["envelope"]["iat_ms"].as_i64().unwrap();
        for (method, target, bytes, ct) in [
            (
                "GET",
                s["target_origin_form"].as_str().unwrap(),
                body(),
                "application/json",
            ),
            (
                "POST",
                "/api/penerimaan-po/v1/preview?q=+",
                body(),
                "application/json",
            ),
            (
                "POST",
                s["target_origin_form"].as_str().unwrap(),
                b"{}".to_vec(),
                "application/json",
            ),
            (
                "POST",
                s["target_origin_form"].as_str().unwrap(),
                body(),
                "text/plain",
            ),
        ] {
            let h = v.header_at(t, now, at).unwrap();
            assert!(matches!(
                v.body_at(h, method, target, &bytes, ct, now, at),
                Err(Rejected::Invalid)
            ));
        }
        assert!(verify(&v, &s, at, t).is_ok());
    }
    #[test]
    fn malformed_mac_fields_and_principals_are_rejected() {
        let (v, s, at) = setup(4);
        let now = s["envelope"]["iat_ms"].as_i64().unwrap();
        let t = s["authorization"].as_str().unwrap();
        assert!(matches!(
            v.header_at(&(t.to_owned() + "x"), now, at),
            Err(Rejected::Invalid)
        ));
        for (field, value) in [
            ("v", serde_json::json!(2)),
            ("aud", serde_json::json!("other")),
            ("boot_id", serde_json::json!("f".repeat(32))),
            ("principal", serde_json::json!("postgres")),
            ("principal", serde_json::json!("lajur_sistem_test")),
            ("principal_oid", serde_json::json!(0)),
            (
                "actor",
                serde_json::json!("00000000-0000-0000-0000-000000000000"),
            ),
            ("unexpected", serde_json::json!(true)),
        ] {
            let mut c = s["envelope"].clone();
            c[field] = value;
            assert!(
                matches!(v.header_at(&token(&c), now, at), Err(Rejected::Invalid)),
                "{field}"
            );
        }
    }
    #[test]
    fn duplicate_claim_is_rejected_even_with_a_valid_mac() {
        let (v, s, at) = setup(4);
        let now = s["envelope"]["iat_ms"].as_i64().unwrap();
        let raw = serde_json::to_string(&s["envelope"]).unwrap();
        let duplicate = format!("{{\"v\":1,{}", &raw[1..]);
        assert!(matches!(
            v.header_at(&sign_bytes(&URL_SAFE_NO_PAD.encode(duplicate)), now, at),
            Err(Rejected::Invalid)
        ));
    }
    #[test]
    fn expiry_future_clock_and_boot_rotation_fail_closed() {
        let (v, s, at) = setup(4);
        let t = s["authorization"].as_str().unwrap();
        let now = s["envelope"]["iat_ms"].as_i64().unwrap();
        assert!(matches!(
            v.header_at(t, now + 18_000, at + Duration::from_millis(18_000)),
            Err(Rejected::Expired)
        ));
        assert!(matches!(
            v.header_at(t, now - 3000, at),
            Err(Rejected::Clock)
        ));
        let rotated = Verifier::at(key(), "f".repeat(32), now, at, 4).unwrap();
        assert!(matches!(
            rotated.header_at(t, now, at),
            Err(Rejected::Invalid)
        ));
        let mut c = s["envelope"].clone();
        c["iat_ms"] = serde_json::json!(now + 3000);
        c["exp_ms"] = serde_json::json!(now + 18000);
        assert!(matches!(
            v.header_at(&token(&c), now, at),
            Err(Rejected::Invalid)
        ));
    }
    #[test]
    fn concurrent_replay_has_exactly_one_winner() {
        let (v, s, at) = setup(4);
        let token = s["authorization"].as_str().unwrap();
        let successes = std::thread::scope(|scope| {
            let handles: Vec<_> = (0..16)
                .map(|_| scope.spawn(|| verify(&v, &s, at, token).is_ok()))
                .collect();
            handles
                .into_iter()
                .map(|h| h.join().unwrap())
                .filter(|ok| *ok)
                .count()
        });
        assert_eq!(successes, 1);
    }
    #[test]
    fn expired_cache_entries_retire_without_accepting_old_clock_or_old_token() {
        let (v, s, at) = setup(1);
        let t = s["authorization"].as_str().unwrap();
        assert!(verify(&v, &s, at, t).is_ok());
        let now = s["envelope"]["iat_ms"].as_i64().unwrap() + 24_000;
        let later = at + Duration::from_millis(24_000);
        let mut c = s["envelope"].clone();
        c["nonce"] = serde_json::json!(URL_SAFE_NO_PAD.encode([9_u8; 16]));
        c["iat_ms"] = serde_json::json!(now);
        c["exp_ms"] = serde_json::json!(now + 15_000);
        let h = v.header_at(&token(&c), now, later).unwrap();
        assert!(
            v.body_at(
                h,
                "POST",
                s["target_origin_form"].as_str().unwrap(),
                &body(),
                "application/json",
                now,
                later
            )
            .is_ok()
        );
        assert!(matches!(v.header_at(t, now, later), Err(Rejected::Expired)));
        assert!(matches!(
            v.header_at(t, now - 24_000, later),
            Err(Rejected::Clock)
        ));
    }
    #[test]
    fn replay_window_covers_both_allowed_clock_offsets_and_submillisecond_rounding() {
        let (v, source, at) = setup(4);
        let anchor = source["envelope"]["iat_ms"].as_i64().unwrap();
        let mut c = source["envelope"].clone();
        // Worst case: clock is +skew, and iat is another +skew in the future.
        c["iat_ms"] = serde_json::json!(anchor + 2 * SKEW_MS);
        c["exp_ms"] = serde_json::json!(anchor + 2 * SKEW_MS + TTL_MS);
        let signed = token(&c);
        let h = v.header_at(&signed, anchor + SKEW_MS, at).unwrap();
        assert!(
            v.body_at(
                h,
                "POST",
                source["target_origin_form"].as_str().unwrap(),
                &body(),
                "application/json",
                anchor + SKEW_MS,
                at
            )
            .is_ok()
        );
        // Later the wall clock is -skew. Both offsets remain within the contract.
        // The fractional final millisecond must not prune a still-valid nonce.
        for delta in [
            Duration::from_millis(19_001),
            Duration::from_micros(23_000_500),
        ] {
            let later = at + delta;
            let wall = anchor + delta.as_millis() as i64 - SKEW_MS;
            let h = v.header_at(&signed, wall, later).unwrap();
            assert!(matches!(
                v.body_at(
                    h,
                    "POST",
                    source["target_origin_form"].as_str().unwrap(),
                    &body(),
                    "application/json",
                    wall,
                    later
                ),
                Err(Rejected::Invalid)
            ));
        }
        let later = at + Duration::from_millis(23_001);
        assert!(matches!(
            v.header_at(&signed, anchor + 21_001, later),
            Err(Rejected::Expired)
        ));
    }

    #[test]
    fn verified_handles_and_context_cannot_cross_verifier_instances_or_boots() {
        let (old, s, at) = setup(4);
        let token = s["authorization"].as_str().unwrap();
        let now = s["envelope"]["iat_ms"].as_i64().unwrap();
        let fresh_same_boot = Verifier::at(
            key(),
            s["envelope"]["boot_id"].as_str().unwrap().into(),
            now,
            at,
            4,
        )
        .unwrap();
        let rotated = Verifier::at(key(), "f".repeat(32), now, at, 4).unwrap();
        for next in [&fresh_same_boot, &rotated] {
            let h = old.header_at(token, now, at).unwrap();
            assert!(matches!(
                next.body_at(
                    h,
                    "POST",
                    s["target_origin_form"].as_str().unwrap(),
                    &body(),
                    "application/json",
                    now,
                    at
                ),
                Err(Rejected::Invalid)
            ));
        }
        let context = verify(&old, &s, at, token).unwrap();
        assert!(matches!(
            rotated.check_start(&context),
            Err(Rejected::Invalid)
        ));
        assert!(matches!(
            fresh_same_boot.check_start(&context),
            Err(Rejected::Invalid)
        ));
    }

    #[test]
    fn cache_full_does_not_evict_a_live_nonce() {
        let (v, s, at) = setup(1);
        let t = s["authorization"].as_str().unwrap();
        assert!(verify(&v, &s, at, t).is_ok());
        let mut c = s["envelope"].clone();
        c["nonce"] = serde_json::json!(URL_SAFE_NO_PAD.encode([9_u8; 16]));
        assert!(matches!(
            verify(&v, &s, at, &token(&c)),
            Err(Rejected::Capacity)
        ));
        assert!(matches!(verify(&v, &s, at, t), Err(Rejected::Invalid)));
    }
}
