//! Read-only asset register for one verified company.
use crate::business::{
    models::{
        Actor, Failure, Id,
        asset_register::{AdjustedBook, AssetFacts, RegisterQuery, RegisteredAsset},
        reads::Page,
    },
    ports::asset_register::AssetRegisterRepository,
    services::listing::{day, search, verify},
};

const MAX_MINOR: i64 = 100_000_000_000_000;
const UNKNOWN: &str = "belum_diketahui";
fn unproven() -> Failure {
    Failure {
        code: "unavailable",
        field: String::new(),
        message: "Nilai buku aset belum dapat direkonsiliasi. Coba lagi.",
    }
}
/// The date must fit the state, or the state itself is not trusted.
fn schedule(code: Option<&str>, next: Option<&str>) -> String {
    let fits = match code {
        Some("belum_aktif" | "selesai" | "dihentikan") => next.is_none(),
        Some("aktif" | "tertahan" | "perlu_koreksi") => next.is_some_and(day),
        _ => false,
    };
    code.filter(|_| fits).unwrap_or(UNKNOWN).to_owned()
}
fn adjusted_is_sound(value: &AdjustedBook, asset: &Id, company: &Id) -> bool {
    let bounded = |minor: i64| (0..=MAX_MINOR).contains(&minor);
    let pending = &value.pending_minor;
    value.asset == *asset
        && value.company == *company
        && value.version <= 999
        && bounded(value.cost)
        && bounded(value.accumulated)
        && bounded(value.book_value)
        && value.cost - value.accumulated == value.book_value
        && !pending.is_empty()
        && pending.len() <= 100
        && pending.bytes().all(|byte| byte.is_ascii_digit())
        && (value.pending_count > 0 || pending.bytes().all(|byte| byte == b'0'))
        && value.book_verified == (value.pending_count == 0)
}
/// A figure is published only when its source journals reconcile.
fn resolve(facts: AssetFacts, company: &Id) -> Result<RegisteredAsset, Failure> {
    let (mut acquisition, mut recognized, mut depreciated, mut book) = ("belum_diakui", None, None, None);
    if let Some(source) = &facts.acquisition {
        let number = |value: &str| value.parse::<i64>().ok();
        match source.recognitions {
            0 => {}
            1 => {
                acquisition = "diakui";
                recognized = source.recognized.as_deref().and_then(number);
                let used = number(&source.depreciated);
                if let (true, Some(cost), Some(used)) = (source.proven, recognized, used)
                    && (0..=cost).contains(&used)
                {
                    (depreciated, book) = (Some(used), Some(cost - used));
                }
            }
            _ => acquisition = "perlu_diperiksa",
        }
    }
    let mut returned = false;
    if !facts.returns.is_empty() {
        let row = &facts.returns[0];
        let number = |value: &str| value.parse::<i64>().unwrap_or(-1);
        let (cost, used) = (number(&row.cost), number(&row.accumulated));
        returned = facts.returns.len() == 1
            && book.is_some()
            && facts.acquisition.as_ref().is_some_and(|source| source.id == row.acquisition_id)
            && Some(cost) == recognized
            && Some(used) == depreciated
            && number(&row.carrying) == cost - used
            && number(&row.gain) >= 0
            && number(&row.vat) >= 0;
        book = returned.then_some(0);
    }
    let expected = facts.returns.is_empty() && acquisition == "diakui" && facts.mode != "belum_ditentukan";
    if expected != facts.adjusted.is_some() {
        return Err(unproven());
    }
    let mut component = None;
    if let Some(value) = &facts.adjusted {
        if !adjusted_is_sound(value, &facts.id, company) {
            return Err(unproven());
        }
        let proven = |minor: i64| value.book_verified.then_some(minor);
        (recognized, depreciated, book) = (proven(value.cost), proven(value.accumulated), proven(value.book_value));
        component = match (value.pending_count, value.version) {
            (0, 0) => None,
            (0, _) if facts.mode == "tanpa" => Some("tanpa"),
            (0, _) => Some("komponen"),
            _ => Some("perlu_rekonsiliasi"),
        };
    }
    let receiving = match (returned, facts.arrived, facts.ready) {
        (true, ..) => "diretur",
        (_, false, _) => "belum_tiba",
        (_, _, false) => "belum_siap",
        _ => "siap",
    };
    let depreciation = match (returned, component, facts.mode.as_str()) {
        (true, ..) => "diretur".to_owned(),
        (_, Some(label), _) => label.to_owned(),
        (_, _, "dengan") => schedule(facts.schedule.as_deref(), facts.next_date.as_deref()),
        (_, _, mode) => mode.to_owned(),
    };
    let text = |minor: Option<i64>| minor.map(|value| value.to_string());
    Ok(RegisteredAsset {
        id: facts.id,
        number: facts.number,
        name: facts.name,
        category: facts.category,
        receiving: receiving.into(),
        depreciation,
        acquisition: acquisition.into(),
        recognized_minor: text(recognized),
        depreciated_minor: text(depreciated),
        book_minor: text(book),
    })
}
pub struct AssetRegister<R>(pub R);
impl<R: AssetRegisterRepository> AssetRegister<R> {
    pub async fn assets(&self, actor: &Actor, query: RegisterQuery) -> Result<Page<RegisteredAsset>, Failure> {
        if actor.company != query.company || !actor.company_admin {
            return Err(Failure::forbidden());
        }
        search(&query.q, query.page, query.per_page)?;
        let snapshot = self.0.assets(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let state = match (row.arrived, row.ready) {
                (false, _) => "belum_tiba",
                (_, false) => "belum_siap",
                _ => "siap",
            };
            let wanted = match query.status {
                "semua" => true,
                "diretur" => !row.returns.is_empty(),
                status => row.returns.is_empty() && (status == state || status == "siap" && row.ready),
            };
            (&row.id, wanted && ["dengan", "tanpa", "belum_ditentukan"].contains(&row.mode.as_str()))
        })?;
        let Page { items, pagination } = snapshot.documents;
        let items = items.into_iter().map(|facts| resolve(facts, &actor.company)).collect::<Result<_, _>>()?;
        Ok(Page { items, pagination })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::business::models::asset_register::{Acquisition, AssetReturn};
    fn id(n: u8) -> Id {
        Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"), "id").unwrap()
    }
    fn facts(mode: &str) -> AssetFacts {
        let acquisition = Acquisition {
            id: id(4),
            recognitions: 1,
            recognized: Some("60000".into()),
            depreciated: "10000".into(),
            proven: true,
        };
        AssetFacts {
            id: id(3),
            number: "AST-1".into(),
            name: "Mesin".into(),
            category: String::new(),
            mode: mode.into(),
            arrived: true,
            ready: false,
            acquisition: Some(acquisition),
            returns: vec![],
            adjusted: None,
            schedule: None,
            next_date: None,
        }
    }
    fn adjusted(version: u32, pending: u64) -> AdjustedBook {
        AdjustedBook {
            asset: id(3),
            company: id(2),
            version,
            cost: 90000,
            accumulated: 20000,
            book_value: 70000,
            book_verified: pending == 0,
            pending_count: pending,
            pending_minor: if pending == 0 { "0".into() } else { "500".into() },
        }
    }
    fn read(facts: AssetFacts) -> Result<RegisteredAsset, &'static str> {
        resolve(facts, &id(2)).map_err(|error| error.code)
    }
    #[test]
    fn a_book_value_needs_one_proven_recognition() {
        let row = read(facts("belum_ditentukan")).unwrap();
        assert_eq!((row.book_minor.as_deref(), row.receiving.as_str()), (Some("50000"), "belum_siap"));
        for (proven, used) in [(false, "10000"), (true, "60001"), (true, "-1")] {
            let mut value = facts("belum_ditentukan");
            let source = value.acquisition.as_mut().unwrap();
            (source.proven, source.depreciated) = (proven, used.into());
            let row = read(value).unwrap();
            assert_eq!((row.recognized_minor.as_deref(), row.book_minor), (Some("60000"), None));
        }
        let mut twice = facts("belum_ditentukan");
        twice.acquisition.as_mut().unwrap().recognitions = 2;
        let row = read(twice).unwrap();
        assert_eq!((row.acquisition.as_str(), row.recognized_minor, row.book_minor), ("perlu_diperiksa", None, None));
        let mut none = facts("tanpa");
        none.acquisition = None;
        assert_eq!(read(none).unwrap().acquisition, "belum_diakui");
    }
    #[test]
    fn adjustments_replace_the_older_figure_or_stop_the_list() {
        assert_eq!(read(facts("dengan")).unwrap_err(), "unavailable");
        let with = |mode: &str, book: AdjustedBook| read(AssetFacts { adjusted: Some(book), ..facts(mode) });
        let row = with("dengan", adjusted(1, 0)).unwrap();
        assert_eq!((row.depreciation.as_str(), row.book_minor.as_deref()), ("komponen", Some("70000")));
        assert_eq!(with("tanpa", adjusted(1, 0)).unwrap().depreciation, "tanpa");
        assert_eq!(with("dengan", adjusted(0, 0)).unwrap().depreciation, UNKNOWN);
        let row = with("dengan", adjusted(1, 2)).unwrap();
        assert_eq!((row.depreciation.as_str(), row.recognized_minor, row.book_minor), ("perlu_rekonsiliasi", None, None));
        let broken = AdjustedBook { book_value: 1, ..adjusted(1, 0) };
        assert_eq!(with("dengan", broken).unwrap_err(), "unavailable");
        let foreign = AdjustedBook { company: id(9), ..adjusted(1, 0) };
        assert_eq!(with("dengan", foreign).unwrap_err(), "unavailable");
    }
    #[test]
    fn a_return_must_match_the_book_it_disposes() {
        let disposal = |carrying: &str| AssetReturn {
            acquisition_id: id(4),
            cost: "60000".into(),
            accumulated: "10000".into(),
            carrying: carrying.into(),
            gain: "0".into(),
            vat: "0".into(),
        };
        let row = read(AssetFacts { returns: vec![disposal("50000")], ..facts("dengan") }).unwrap();
        assert_eq!((row.receiving.as_str(), row.book_minor.as_deref()), ("diretur", Some("0")));
        let row = read(AssetFacts { returns: vec![disposal("1")], ..facts("dengan") }).unwrap();
        assert_eq!((row.receiving.as_str(), row.book_minor), ("belum_siap", None));
    }
    #[test]
    fn a_schedule_state_must_fit_its_date() {
        assert_eq!(schedule(Some("aktif"), Some("2026-12-20")), "aktif");
        for (code, next) in [(Some("aktif"), None), (Some("selesai"), Some("2026-12-20")), (Some("lain"), None), (None, None)] {
            assert_eq!(schedule(code, next), UNKNOWN);
        }
    }
}
