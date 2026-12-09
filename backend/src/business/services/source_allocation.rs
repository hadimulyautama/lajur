//! Exact cumulative allocation over an immutable source value. This is not a
//! costing method: the source has already been valued by the canonical engine.
//! Aggregate arithmetic is not a lineage/dependency guard. The repository must
//! also lock and validate source version, event order and downstream consumers.
use super::input::MAX_QUANTITY_MICROS;
use crate::business::models::Failure;
const MAX_TOTAL: u64 = 100_000_000_000_000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Allocation {
    pub value_minor: u64,
    pub remaining_quantity_micros: u64,
    pub remaining_value_minor: u64,
}
fn cumulative(total: u64, quantity: u64, source_quantity: u64) -> u64 {
    // Bound: 1e14 * 1e15 < u128::MAX. Half-up, matching nonnegative PG round().
    let numerator = u128::from(total) * u128::from(quantity);
    ((numerator + u128::from(source_quantity) / 2) / u128::from(source_quantity)) as u64
}
pub fn allocate(
    source_quantity: u64,
    source_value: u64,
    used_quantity: u64,
    used_value: u64,
    requested: u64,
) -> Result<Allocation, Failure> {
    let invalid = || {
        Failure::invalid(
            "items",
            "Alokasi sumber tidak konsisten; tidak ada perubahan disimpan.",
        )
    };
    if source_quantity == 0
        || source_quantity > MAX_QUANTITY_MICROS
        || source_value > MAX_TOTAL
        || requested == 0
        || used_quantity > source_quantity
        || used_value > source_value
    {
        return Err(invalid());
    }
    if used_value != cumulative(source_value, used_quantity, source_quantity) {
        return Err(Failure {
            code: "conflict",
            field: "items".into(),
            message: "Urutan alokasi sumber berubah. Periksa transaksi terkait sebelum melanjutkan.",
        });
    }
    let after = used_quantity
        .checked_add(requested)
        .filter(|v| *v <= source_quantity)
        .ok_or(Failure {
            code: "insufficient_source",
            field: "items".into(),
            message: "Jumlah melampaui sisa sumber yang tersedia.",
        })?;
    let after_value = cumulative(source_value, after, source_quantity);
    Ok(Allocation {
        value_minor: after_value - used_value,
        remaining_quantity_micros: source_quantity - after,
        remaining_value_minor: source_value - after_value,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    const U: u64 = 1_000_000;
    #[test]
    fn partial_billing_consumes_source_value_without_receiving_stock_again() {
        let a = allocate(60 * U, 1_500_000_000, 0, 0, 40 * U).unwrap();
        assert_eq!(
            a,
            Allocation {
                value_minor: 1_000_000_000,
                remaining_quantity_micros: 20 * U,
                remaining_value_minor: 500_000_000
            }
        );
        let b = allocate(60 * U, 1_500_000_000, 40 * U, a.value_minor, 20 * U).unwrap();
        assert_eq!(a.value_minor + b.value_minor, 1_500_000_000);
        assert_eq!(b.remaining_value_minor, 0);
        assert!(allocate(60 * U, 1_500_000_000, 40 * U, a.value_minor, 21 * U).is_err());
    }
    #[test]
    fn fractional_last_allocation_reconciles_every_minor_unit() {
        let a = allocate(3 * U, 1, 0, 0, U).unwrap();
        assert_eq!(a.value_minor, 0);
        let b = allocate(3 * U, 1, U, 0, U).unwrap();
        assert_eq!(b.value_minor, 1);
        let c = allocate(3 * U, 1, 2 * U, 1, U).unwrap();
        assert_eq!(c.value_minor, 0);
        assert_eq!(a.value_minor + b.value_minor + c.value_minor, 1);
    }
    #[test]
    fn true_zero_is_valid_and_unknown_is_not_an_amount_parameter() {
        let a = allocate(U, 0, 0, 0, U).unwrap();
        assert_eq!(a.value_minor, 0);
        assert_eq!(a.remaining_quantity_micros, 0);
    }
    #[test]
    fn corrupt_or_out_of_order_allocations_are_not_rounded_into_a_new_balance() {
        assert!(allocate(3 * U, 1, U, 1, U).is_err());
        assert!(allocate(U, 2, 2 * U, 0, U).is_err());
        assert!(allocate(U, 2, 0, 3, U).is_err());
        assert!(allocate(0, 1, 0, 0, U).is_err());
        assert!(allocate(U, 1, 0, 0, 0).is_err());
    }
    #[test]
    fn upper_bounds_and_single_micro_quantity_do_not_overflow() {
        assert_eq!(
            allocate(MAX_QUANTITY_MICROS, MAX_TOTAL, 0, 0, MAX_QUANTITY_MICROS)
                .unwrap()
                .value_minor,
            MAX_TOTAL
        );
        assert_eq!(allocate(1, 1, 0, 0, 1).unwrap().value_minor, 1);
        assert!(allocate(MAX_QUANTITY_MICROS + 1, MAX_TOTAL, 0, 0, 1).is_err());
    }
    #[test]
    fn balanced_aggregates_do_not_claim_to_prove_event_order() {
        // Deleting the first of three 1-unit/1-minor allocations leaves (2,2).
        // Arithmetic still balances; only persisted lineage can reject this.
        assert_eq!(allocate(3 * U, 3, 2 * U, 2, U).unwrap().value_minor, 1);
    }
}
