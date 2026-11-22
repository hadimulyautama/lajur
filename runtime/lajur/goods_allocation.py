"""Candidate goods-billing arithmetic, not an authorized posting boundary.

No database/HTTP access or mutations. Trusted services must validate the actual
company, source relations, locks and current immutable allocations before use.
"""

from __future__ import annotations

from dataclasses import dataclass

from .accounting import MAX_MINOR, ValidationError
from .inventory import MAX_QUANTITY


def _integer(value: int, maximum: int, *, zero: bool = False) -> None:
    if type(value) is not int or not (0 if zero else 1) <= value <= maximum:
        raise ValidationError("Alokasi barang memerlukan integer presisi dalam batas yang didukung.")


def _identity(value: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValidationError("ID sumber alokasi barang tidak valid.")


def _cumulative(total: int, quantity: int, maximum_quantity: int) -> int:
    return (2 * total * quantity + maximum_quantity) // (2 * maximum_quantity)


@dataclass(frozen=True)
class ContractLine:
    id: str
    quantity_milli: int
    net_minor: int
    tax_minor: int
    billed_quantity_milli: int = 0

    def __post_init__(self) -> None:
        _identity(self.id)
        _integer(self.quantity_milli, MAX_QUANTITY)
        _integer(self.net_minor, MAX_MINOR, zero=True)
        _integer(self.tax_minor, MAX_MINOR, zero=True)
        _integer(self.billed_quantity_milli, self.quantity_milli, zero=True)
        if self.net_minor + self.tax_minor > MAX_MINOR:
            raise ValidationError("Nilai kontrak barang melampaui batas nominal.")


@dataclass(frozen=True)
class DeliveryLine:
    id: str
    contract_line_id: str
    quantity_milli: int
    cost_minor: int
    billed_quantity_milli: int = 0

    def __post_init__(self) -> None:
        _identity(self.id)
        _identity(self.contract_line_id)
        _integer(self.quantity_milli, MAX_QUANTITY)
        _integer(self.cost_minor, MAX_MINOR, zero=True)
        _integer(self.billed_quantity_milli, self.quantity_milli, zero=True)


@dataclass(frozen=True)
class Allocation:
    delivery_line_id: str
    quantity_milli: int
    net_minor: int
    tax_minor: int
    attributed_cost_minor: int
    contract_quantity_before: int
    delivery_quantity_before: int

    @property
    def financial_minor(self) -> int:
        return self.net_minor + self.tax_minor


def allocate(
    contract: ContractLine, deliveries: list[DeliveryLine], requested: dict[str, int]
) -> list[Allocation]:
    """Allocate explicit source quantities in stable ID order, never stock FIFO.

    Zero net/tax is a real possible result. The future factory must group it in a
    positive invoice or record nonposting fulfillment, never fabricate money.
    """
    if (
        not isinstance(deliveries, list)
        or not 1 <= len(deliveries) <= 50
        or any(not isinstance(item, DeliveryLine) for item in deliveries)
        or len({item.id for item in deliveries}) != len(deliveries)
        or any(item.contract_line_id != contract.id for item in deliveries)
    ):
        raise ValidationError("Sumber pengiriman tidak unik atau bukan rincian kontrak ini.")
    pool = {item.id: item for item in deliveries}
    if (
        not isinstance(requested, dict)
        or not requested
        or set(requested) - set(pool)
        or sum(item.quantity_milli for item in deliveries) > contract.quantity_milli
        or sum(item.billed_quantity_milli for item in deliveries) > contract.billed_quantity_milli
    ):
        raise ValidationError("Snapshot atau pilihan pemenuhan tidak sesuai kontrak.")
    for identity, quantity in requested.items():
        _integer(quantity, MAX_QUANTITY)
        item = pool[identity]
        if quantity > item.quantity_milli - item.billed_quantity_milli:
            raise ValidationError("Kuantitas tagihan melampaui sisa pengiriman.")
    if sum(requested.values()) > contract.quantity_milli - contract.billed_quantity_milli:
        raise ValidationError("Kuantitas tagihan melampaui plafon kontrak.")
    quantity_before = contract.billed_quantity_milli
    result = []
    for identity in sorted(requested):
        quantity = requested[identity]
        item = pool[identity]
        quantity_after = quantity_before + quantity
        result.append(
            Allocation(
                identity,
                quantity,
                _cumulative(contract.net_minor, quantity_after, contract.quantity_milli)
                - _cumulative(contract.net_minor, quantity_before, contract.quantity_milli),
                _cumulative(contract.tax_minor, quantity_after, contract.quantity_milli)
                - _cumulative(contract.tax_minor, quantity_before, contract.quantity_milli),
                _cumulative(item.cost_minor, item.billed_quantity_milli + quantity, item.quantity_milli)
                - _cumulative(item.cost_minor, item.billed_quantity_milli, item.quantity_milli),
                quantity_before,
                item.billed_quantity_milli,
            )
        )
        quantity_before = quantity_after
    return result
