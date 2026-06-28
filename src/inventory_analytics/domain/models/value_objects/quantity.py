from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Union

@dataclass(frozen=True)
class Quantity:
    value: Decimal
    unit: str = "pcs"

    def __post_init__(self):
        # Ensure value is Decimal
        if not isinstance(self.value, Decimal):
            try:
                object.__setattr__(self, 'value', Decimal(str(self.value)))
            except InvalidOperation:
                raise ValueError(f"Invalid quantity value: {self.value}")

    @classmethod
    def zero(cls, unit: str = "pcs") -> 'Quantity':
        return cls(Decimal(0), unit)

    # ... keep the rest of the methods unchanged (__add__, __sub__, etc.)
    def __add__(self, other: 'Quantity') -> 'Quantity':
        if self.unit != other.unit:
            raise ValueError("Cannot add quantities with different units")
        return Quantity(self.value + other.value, self.unit)

    def __sub__(self, other: 'Quantity') -> 'Quantity':
        if self.unit != other.unit:
            raise ValueError("Cannot subtract quantities with different units")
        return Quantity(self.value - other.value, self.unit)

    def __mul__(self, factor: Decimal) -> 'Quantity':
        return Quantity(self.value * factor, self.unit)

    def __neg__(self) -> 'Quantity':
        return Quantity(-self.value, self.unit)

    def __abs__(self) -> 'Quantity':
        return Quantity(abs(self.value), self.unit)