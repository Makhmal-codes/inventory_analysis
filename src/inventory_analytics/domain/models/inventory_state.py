from dataclasses import dataclass, field
from .value_objects.quantity import Quantity
from .value_objects.money import Money
from decimal import Decimal
import warnings

@dataclass
class InventoryState:
    product_code: str
    quantity: Quantity = field(default_factory=Quantity.zero)
    total_cost: Money = field(default_factory=Money.zero)

    @property
    def average_cost(self) -> Money:
        if self.quantity.value == 0:
            return Money.zero()
        return Money(self.total_cost.amount / Decimal(str(self.quantity.value)))

    def add_purchase(self, qty: Quantity, cost: Money):
        self.quantity += qty
        self.total_cost += cost

    def apply_sale(self, qty: Quantity) -> Money:
        """Reduce inventory and return cost of goods sold (COGS) using current avg cost.
        Allows negative inventory with a warning."""
        avg_cost = self.average_cost
        cogs = Money(avg_cost.amount * Decimal(str(qty.value)))
        self.quantity -= qty
        self.total_cost -= Money(avg_cost.amount * Decimal(str(qty.value)))
        if self.quantity.value < 0:
            warnings.warn(f"Negative inventory for product {self.product_code}: {self.quantity.value}")
        return cogs

    def apply_adjustment(self, qty_delta: Quantity, zero_cost: bool = False):
        if qty_delta.value > 0:
            if zero_cost:
                self.quantity += qty_delta
                # total_cost unchanged
            else:
                add_cost = self.average_cost if self.quantity.value > 0 else Money.zero()
                self.quantity += qty_delta
                self.total_cost += Money(add_cost.amount * Decimal(str(qty_delta.value)))
        else:  # loss
            removal_cost = self.average_cost
            self.quantity += qty_delta  # qty_delta is negative
            self.total_cost -= Money(removal_cost.amount * Decimal(str(abs(qty_delta.value))))