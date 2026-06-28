from dataclasses import dataclass
from enum import Enum, auto
from .value_objects.money import Money
from .value_objects.quantity import Quantity
from .value_objects.jalali_date import JalaliDate

class TransactionType(Enum):
    PURCHASE = auto()   # in > 0
    SALE = auto()       # out > 0
    ADJUSTMENT_IN = auto()   # warehouse adjustment adding stock
    ADJUSTMENT_OUT = auto()  # warehouse adjustment removing stock

@dataclass
class Transaction:
    date: JalaliDate
    product_code: str
    product_name: str          # for reference, not grouping
    tx_type: TransactionType
    quantity: Quantity
    unit_price: Money          # per unit price
    total_price: Money
    description: str = ""