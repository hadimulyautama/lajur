"""Independent executable oracle for financial-source QA; never used for application posting.

Quantities are integer micro base units. Values are integer currency minor units.
This describes financial provenance, never physical lot identity.
"""
from dataclasses import dataclass, replace
from collections import defaultdict

ALGORITHM = "remaining-halfup-lastcarry-v1"
METHODS = frozenset(("FIFO", "AVERAGE"))
MAX_QUANTITY = 10**15
MAX_VALUE = 10**14

class Invalid(ValueError):
    pass

def integer(value, maximum, label, *, positive=False):
    if type(value) is not int or not (1 if positive else 0) <= value <= maximum:
        raise Invalid(label + " tidak valid.")
    return value

def balance_integer(value, label, *, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise Invalid(label + " tidak valid.")
    return value

def allocate(quantity, value, take):
    """Versioned HALF_UP allocation on the remaining source, final take carries residue."""
    balance_integer(quantity, "Saldo jumlah", positive=True)
    balance_integer(value, "Saldo nilai")
    balance_integer(take, "Jumlah keluar", positive=True)
    if take > quantity:
        raise Invalid("Jumlah keluar melebihi saldo.")
    return value if take == quantity else (2 * value * take + quantity) // (2 * quantity)

@dataclass(frozen=True)
class Source:
    id: str
    warehouse: str
    product: str
    quantity: int
    value: int
    origin_day: str
    origin_ordinal: int
    origin_id: str

    def __post_init__(self):
        balance_integer(self.quantity, "Saldo sumber", positive=True)
        balance_integer(self.value, "Nilai sumber")
        integer(self.origin_ordinal, 2**63-1, "Urutan asal")
        if not all(isinstance(v,str) and v for v in (self.id,self.warehouse,self.product,self.origin_day,self.origin_id)):
            raise Invalid("Identitas sumber tidak valid.")

    @property
    def order(self):
        return self.origin_day, self.origin_ordinal, self.origin_id, self.id

@dataclass(frozen=True)
class Use:
    source: str
    quantity: int
    value: int

def consume(sources, quantity, method):
    """Quote one aggregate SKU request; never quote duplicate input rows separately."""
    if method not in METHODS:
        raise Invalid("Pilih metode biaya di Pengaturan.")
    balance_integer(quantity, "Jumlah bahan")
    sources=tuple(sources)
    if len({s.id for s in sources}) != len(sources):
        raise Invalid("Sumber biaya ganda.")
    if len({(s.warehouse,s.product) for s in sources}) > 1:
        raise Invalid("Sumber harus berasal dari satu barang dan gudang.")
    if quantity == 0:
        return (), sources
    if sum(s.quantity for s in sources) < quantity:
        raise Invalid("Saldo bahan tidak cukup.")
    if method == "AVERAGE" and len(sources) != 1:
        raise Invalid("Pool rata-rata belum dikonsolidasikan.")
    remaining=quantity;uses=[];left=[]
    for source in sorted(sources,key=lambda s:s.order):
        take=min(remaining,source.quantity)
        if take:
            value=allocate(source.quantity,source.value,take)
            uses.append(Use(source.id,take,value));remaining-=take
            if take < source.quantity:
                left.append(replace(source,quantity=source.quantity-take,value=source.value-value))
        else:
            left.append(source)
    return tuple(uses),tuple(left)

def group_inputs(rows):
    """Aggregate base quantities before rounding, preserving no monetary row-order effect."""
    grouped=defaultdict(int)
    for warehouse,product,quantity in rows:
        integer(quantity,MAX_QUANTITY,"Jumlah bahan")
        grouped[warehouse,product]+=quantity
        integer(grouped[warehouse,product],MAX_QUANTITY,"Total jumlah bahan")
    return tuple((w,p,q) for (w,p),q in sorted(grouped.items()) if q)

def distribute(value, quantities):
    """Drill-down only: distribute a fixed aggregate value, last row carries residue."""
    integer(value,MAX_VALUE,"Nilai bahan")
    quantities=tuple(quantities)
    for q in quantities:
        integer(q,MAX_QUANTITY,"Jumlah rincian")
    total=sum(quantities)
    if not total:
        if value:
            raise Invalid("Nilai tanpa jumlah tidak sah.")
        return tuple(0 for _ in quantities)
    left=value;result=[]
    for q in quantities:
        v=allocate(total,left,q) if q else 0
        result.append(v);total-=q;left-=v
    return tuple(result)

def conversion(sources, inputs, output, costs, method):
    """Consume all gross existing inputs before creating the one output, including self SKU.

    Output is (warehouse, product, microquantity); cost values are confirmed actual
    production expense minor units. No policy default, formula expansion or byproducts.
    """
    if method not in METHODS:
        raise Invalid("Pilih metode biaya di Pengaturan.")
    sources=tuple(sources);inputs=group_inputs(inputs);costs=tuple(costs)
    warehouse,product,quantity=output
    integer(quantity,MAX_QUANTITY,"Jumlah hasil",positive=True)
    if not inputs or any(w != warehouse for w,_,_ in inputs):
        raise Invalid("Konversi memerlukan bahan positif dari gudang yang sama.")
    for cost in costs:
        integer(cost,MAX_VALUE,"Biaya produksi aktual")
    uses=[];left=list(sources)
    for w,p,q in inputs:
        chosen=[s for s in left if (s.warehouse,s.product)==(w,p)]
        taken,rest=consume(chosen,q,method)
        left=[s for s in left if (s.warehouse,s.product)!=(w,p)]+list(rest)
        uses.extend(taken)
    value=sum(u.value for u in uses)+sum(costs)
    integer(value,MAX_VALUE,"Total nilai hasil")
    return dict(algorithm=ALGORITHM,method=method,inputs=inputs,uses=tuple(uses),
                remaining=tuple(left),output=(warehouse,product,quantity,value))
