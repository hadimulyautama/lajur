"""Independent synthetic financial oracle; never imported by application writers.

Quantities are integer micro base units; amounts are integer rupiah sen. Account
names are semantic aliases for QA to map to its own chart. No application/SQL
helpers, production data, tax-rate policy, database or replay emulation is used.
FIFO returns enter as new receipts; their historical cost bucket is independent
of the destination's current cost. Damaged returns require a separate model.
"""
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction

MICRO = 1_000_000
SEN = 100
MAX_QUANTITY = 10**15
MAX_VALUE = 10**14


def _integer(value, *, positive=False, maximum=None):
    if type(value) is not int or value < (1 if positive else 0):
        raise ValueError("Expected a nonnegative integer, not bool/float.")
    if maximum is not None and value > maximum:
        raise ValueError("Value exceeds the supported source limit.")
    return value


def _scaled(text, scale):
    if not isinstance(text, str):
        raise ValueError("Use an exact decimal string.")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal string.") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError("Expected a finite nonnegative decimal.")
    # Fraction avoids Decimal context rounding even for deliberately large input.
    exact = Fraction(amount) * scale
    if exact.denominator != 1:
        raise ValueError("Precision exceeds the integer unit.")
    return exact.numerator


def quantity(text):
    """Base quantity string -> micro units, without silently rounding."""
    return _integer(_scaled(text, MICRO), maximum=MAX_QUANTITY)


def money(text):
    """Rupiah string -> sen, without silently rounding."""
    return _integer(_scaled(text, SEN), maximum=MAX_VALUE)


def historical_share(remaining_quantity, remaining_cost, take):
    """Exact nonnegative HALF_UP; the final quantity takes all remaining cost."""
    _integer(remaining_quantity, positive=True)
    _integer(remaining_cost)
    _integer(take, positive=True)
    if take > remaining_quantity:
        raise ValueError("Return exceeds the remaining source quantity.")
    if take == remaining_quantity:
        return remaining_cost
    exact = Fraction(remaining_cost * take, remaining_quantity)
    whole, residue = divmod(exact.numerator, exact.denominator)
    return whole + int(residue * 2 >= exact.denominator)


@dataclass(frozen=True)
class ReturnBucket:
    """One physical-out version/item shared by all invoices linked to that source.

    This is an arithmetic oracle, not a substitute for tenant FKs, locking,
    permission/period checks, durable idempotency or runtime concurrency tests.
    """
    company: str
    physical_version: str
    item: str
    original_quantity: int
    original_cost: int
    returned_quantity: int = 0
    returned_cost: int = 0

    def __post_init__(self):
        if not all(isinstance(x, str) and x for x in
                   (self.company, self.physical_version, self.item)):
            raise ValueError("An explicit company/version/item is required.")
        _integer(self.original_quantity, positive=True, maximum=MAX_QUANTITY)
        _integer(self.original_cost, maximum=MAX_VALUE)
        _integer(self.returned_quantity)
        _integer(self.returned_cost)
        if (self.returned_quantity > self.original_quantity or
                self.returned_cost > self.original_cost or
                (not self.returned_quantity and self.returned_cost) or
                (self.returned_quantity == self.original_quantity and
                 self.returned_cost != self.original_cost)):
            raise ValueError("Inconsistent remaining historical bucket.")

    @property
    def remaining_quantity(self):
        return self.original_quantity - self.returned_quantity

    @property
    def remaining_cost(self):
        return self.original_cost - self.returned_cost

    def take(self, amount, *, condition="saleable"):
        if condition != "saleable":
            raise ValueError("Damaged/recoverable-value returns need their own model.")
        cost = historical_share(self.remaining_quantity, self.remaining_cost, amount)
        return cost, replace(self, returned_quantity=self.returned_quantity + amount,
                             returned_cost=self.returned_cost + cost)


@dataclass(frozen=True)
class Layer:
    """Financial quantity/value; tuple order is FIFO age, never a physical lot."""
    quantity: int
    cost: int

    def __post_init__(self):
        _integer(self.quantity, positive=True)
        _integer(self.cost)


def consume(layers, amount, method):
    """Independent FIFO or moving-average arithmetic for ONE scoped SKU/gudang.

    Callers must select the company's warehouse/product first; this pure math
    oracle cannot prove runtime RLS, physical identity or tenant authorization.
    """
    layers = tuple(layers)
    _integer(amount, positive=True, maximum=MAX_QUANTITY)
    if method not in ("FIFO", "AVERAGE"):
        raise ValueError("Unknown approved method.")
    if any(not isinstance(layer, Layer) for layer in layers):
        raise ValueError("Expected financial layers.")
    available = sum(layer.quantity for layer in layers)
    if amount > available:
        raise ValueError("Insufficient quantity.")
    if method == "AVERAGE":
        total = sum(layer.cost for layer in layers)
        cost = historical_share(available, total, amount)
        return cost, (() if amount == available else
                      (Layer(available - amount, total - cost),))
    cost = 0
    remaining = amount
    after = []
    for layer in layers:
        take = min(layer.quantity, remaining)
        if not take:
            after.append(layer)
            continue
        portion = historical_share(layer.quantity, layer.cost, take)
        cost += portion
        remaining -= take
        if take < layer.quantity:
            after.append(Layer(layer.quantity - take, layer.cost - portion))
    return cost, tuple(after)


@dataclass(frozen=True)
class Event:
    day: str
    label: str
    lines: tuple

    def __post_init__(self):
        date.fromisoformat(self.day)
        if not self.label or not self.lines:
            raise ValueError("An event needs a label and balanced lines.")
        for account, value in self.lines:
            if not isinstance(account, str) or not account or type(value) is not int or not value:
                raise ValueError("Journal lines need an account and nonzero integer sen.")
        if sum(value for _, value in self.lines):
            raise ValueError("Event is not balanced.")


def balances(events, cutoff):
    """Signed debit balances at an inclusive date; future events stay excluded."""
    end = date.fromisoformat(cutoff)
    result = {}
    for event in events:
        if date.fromisoformat(event.day) <= end:
            for account, amount in event.lines:
                result[account] = result.get(account, 0) + amount
    return {account: amount for account, amount in result.items() if amount}


def phased_60_40(method, *, with_return=False):
    """Accounting67 oracle: 100 bags*25 kg; 40m sales, 28m original cost.

    A: 60 bags delivered Dec31, invoiced Jan2, DP5m+cash7m. B: 40 bags
    delivered/invoiced Jan5, cash16m. Optional B return10 bags/4m Jan6,
    refunded separately 2m+2m. These are synthetic facts, not tax policy.
    """
    layers = (Layer(quantity("1000"), money("10000000")),
              Layer(quantity("1500"), money("18000000")))
    a_cost, after_a = consume(layers, quantity("1500"), method)
    b_cost, after_b = consume(after_a, quantity("1000"), method)

    def event(day, label, *pairs):
        return Event(day, label, tuple((account, money(amount) * sign)
                                      for account, amount, sign in pairs))

    events = [
        event("2026-12-01", "opening", ("inventory", "10000000", 1), ("opening_equity", "10000000", -1)),
        event("2026-12-02", "purchase", ("inventory", "18000000", 1), ("supplier_payable", "18000000", -1)),
        event("2026-12-28", "advance", ("bank", "5000000", 1), ("advance_net", "5000000", -1)),
        Event("2026-12-31", "delivery_A", (("unbilled", money("24000000")), ("revenue", -money("24000000")), ("cogs", a_cost), ("inventory", -a_cost))),
        event("2027-01-02", "invoice_A", ("receivable", "24000000", 1), ("unbilled", "24000000", -1)),
        event("2027-01-02", "apply_advance_A", ("advance_net", "5000000", 1), ("receivable", "5000000", -1)),
        event("2027-01-02", "receipt_A", ("bank", "7000000", 1), ("receivable", "7000000", -1)),
        Event("2027-01-05", "delivery_B", (("unbilled", money("16000000")), ("revenue", -money("16000000")), ("cogs", b_cost), ("inventory", -b_cost))),
        event("2027-01-05", "invoice_B", ("receivable", "16000000", 1), ("unbilled", "16000000", -1)),
        event("2027-01-05", "receipt_B", ("bank", "16000000", 1), ("receivable", "16000000", -1)),
    ]
    return_cost = 0
    ending = after_b
    if with_return:
        bucket = ReturnBucket("QA-A", "delivery-B-v1", "bag", quantity("1000"), b_cost)
        return_cost, _ = bucket.take(quantity("250"))
        ending = (Layer(quantity("250"), return_cost),)
        events.extend([
            Event("2027-01-06", "return_B", (("revenue", money("4000000")), ("customer_credit", -money("4000000")), ("inventory", return_cost), ("cogs", -return_cost))),
            event("2027-01-07", "refund_B_1", ("customer_credit", "2000000", 1), ("bank", "2000000", -1)),
            event("2027-01-08", "refund_B_2", ("customer_credit", "2000000", 1), ("bank", "2000000", -1)),
        ])
    return dict(events=tuple(events), a_cost=a_cost, b_cost=b_cost,
                after_a=after_a, ending=ending, return_cost=return_cost)


def tax_777_fixture():
    """Reviewed fixed facts only: 1m net+110k VAT; DP333k; AR777k.

    Separate semantic aliases retain the 300k net advance and 33k DP-tax
    clearing. QA may map them to the approved chart; clearing is not VAT again.
    No VAT rate calculation or cross-version tax decision is made here.
    """
    def event(day, label, *pairs):
        return Event(day, label, tuple((account, money(amount) * sign)
                                      for account, amount, sign in pairs))
    return (
        event("2026-12-28", "advance_taxed", ("bank", "333000", 1), ("advance_net", "300000", -1), ("vat", "33000", -1)),
        event("2026-12-31", "delivery_taxed", ("unbilled", "1110000", 1), ("revenue", "1000000", -1), ("vat", "77000", -1), ("advance_tax_clearing", "33000", -1)),
        event("2027-01-02", "invoice_taxed", ("receivable", "1110000", 1), ("unbilled", "1110000", -1)),
        event("2027-01-02", "apply_advance_taxed", ("advance_net", "300000", 1), ("advance_tax_clearing", "33000", 1), ("receivable", "333000", -1)),
    )
