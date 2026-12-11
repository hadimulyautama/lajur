//! Exact textual input boundaries. PostgreSQL's canonical snapshot remains the
//! authority for stock, monetary allocation and journals under transaction locks.
use crate::business::models::Failure;

pub const QUANTITY_SCALE: u64 = 1_000_000;
pub const MAX_QUANTITY_MICROS: u64 = 1_000_000_000 * QUANTITY_SCALE;
pub const MAX_UNIT_COST_MINOR: u64 = 999_999_999_999_999;

pub fn scaled_decimal(raw: &str, digits: usize, max: u64, field: &str) -> Result<u64, Failure> {
    let error = || {
        Failure::invalid(
            field,
            "Periksa angka dan jumlah desimal; tanpa pemisah ribuan.",
        )
    };
    if raw.is_empty() || raw.len() > 32 {
        return Err(error());
    }
    let mut pieces = raw.split('.');
    let whole = pieces.next().ok_or_else(error)?;
    let fraction = pieces.next();
    if pieces.next().is_some()
        || whole.is_empty()
        || !whole.bytes().all(|b| b.is_ascii_digit())
        || (whole.len() > 1 && whole.starts_with('0'))
    {
        return Err(error());
    }
    let frac = fraction.unwrap_or("");
    if fraction.is_some()
        && (frac.is_empty() || frac.len() > digits || !frac.bytes().all(|b| b.is_ascii_digit()))
    {
        return Err(error());
    }
    let scale = 10_u64.pow(digits as u32);
    let integer = whole.parse::<u64>().map_err(|_| error())?;
    let fraction = if frac.is_empty() {
        0
    } else {
        frac.parse::<u64>()
            .map_err(|_| error())?
            .checked_mul(10_u64.pow((digits - frac.len()) as u32))
            .ok_or_else(error)?
    };
    let value = integer
        .checked_mul(scale)
        .and_then(|n| n.checked_add(fraction))
        .ok_or_else(error)?;
    if value > max {
        return Err(error());
    }
    Ok(value)
}
pub fn quantity(raw: &str, field: &str) -> Result<u64, Failure> {
    scaled_decimal(raw, 6, MAX_QUANTITY_MICROS, field)
}
pub fn minor(raw: &str, field: &str) -> Result<u64, Failure> {
    scaled_decimal(raw, 0, MAX_UNIT_COST_MINOR, field)
}
pub fn text(raw: &str, max: usize, required: bool, field: &str) -> Result<(), Failure> {
    bounded_text(raw, max, required, field, false)
}
pub fn text_lines(raw: &str, max: usize, required: bool, field: &str) -> Result<(), Failure> {
    bounded_text(raw, max, required, field, true)
}
fn bounded_text(raw: &str, max: usize, required: bool, field: &str, lines: bool) -> Result<(), Failure> {
    if raw != raw.trim()
        || raw.chars().count() > max
        || raw.chars().any(|c| c.is_control() && !(lines && matches!(c, '\n' | '\r' | '\t')))
        || (required && raw.is_empty())
    {
        return Err(Failure::invalid(
            field,
            "Periksa kelengkapan dan panjang isian.",
        ));
    }
    Ok(())
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Day(u32);
impl Day {
    pub fn parse(raw: &str, field: &str) -> Result<Self, Failure> {
        let invalid = || Failure::invalid(field, "Tanggal harus sah dan berformat YYYY-MM-DD.");
        let b = raw.as_bytes();
        if b.len() != 10
            || b[4] != b'-'
            || b[7] != b'-'
            || !b
                .iter()
                .enumerate()
                .all(|(i, c)| [4, 7].contains(&i) || c.is_ascii_digit())
        {
            return Err(invalid());
        }
        let year = raw[..4].parse::<u32>().map_err(|_| invalid())?;
        let month = raw[5..7].parse::<u32>().map_err(|_| invalid())?;
        let day = raw[8..].parse::<u32>().map_err(|_| invalid())?;
        let leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
        let limit = match month {
            1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
            4 | 6 | 9 | 11 => 30,
            2 => {
                if leap {
                    29
                } else {
                    28
                }
            }
            _ => 0,
        };
        if year == 0 || day == 0 || day > limit {
            return Err(invalid());
        }
        Ok(Self(year * 10000 + month * 100 + day))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn quantities_are_exact_and_bounded() {
        assert_eq!(quantity("10000", "q").unwrap(), 10_000_000_000);
        assert_eq!(quantity("0.000001", "q").unwrap(), 1);
        assert_eq!(quantity("0.333333", "q").unwrap(), 333333);
        assert_eq!(quantity("1000000000", "q").unwrap(), MAX_QUANTITY_MICROS);
        for value in [
            "-1",
            "NaN",
            "Infinity",
            "1e3",
            "1,000",
            "01",
            "1.",
            "1.0000001",
            "1000000000.000001",
        ] {
            assert!(quantity(value, "q").is_err(), "{value}");
        }
    }
    #[test]
    fn minor_units_are_integers_without_float_or_grouping() {
        assert_eq!(minor("1", "cost").unwrap(), 1);
        assert_eq!(minor("25000000", "cost").unwrap(), 25_000_000);
        for value in ["0.01", "1.0", "1,000", "-1", "01", "1000000000000000"] {
            assert!(minor(value, "cost").is_err(), "{value}");
        }
    }
    #[test]
    fn calendar_rejects_nonexistent_dates() {
        for date in [
            "2026-02-29",
            "2100-02-29",
            "2026-04-31",
            "0000-01-01",
            "2026-1-01",
            "2026-01-00",
        ] {
            assert!(Day::parse(date, "date").is_err(), "{date}");
        }
        assert!(Day::parse("2000-02-29", "date").is_ok());
        assert!(Day::parse("2028-02-29", "date").is_ok());
        assert!(
            Day::parse("2026-12-31", "date").unwrap() < Day::parse("2027-01-01", "date").unwrap()
        );
    }
}
