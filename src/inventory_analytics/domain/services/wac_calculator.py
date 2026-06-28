# src/inventory_analytics/domain/services/wac_calculator.py
"""
Weighted Average Cost engine – processes transactions and updates inventory state.
The adjustment cost policy (zero / current) is read from config.toml
but can be overridden by passing a value to the constructor.
"""

from decimal import Decimal
from ..models.transaction import Transaction
from ..models.inventory_state import InventoryState
from ..models.value_objects.money import Money
from ..models.value_objects.quantity import Quantity
from ...infrastructure.config.settings import settings


class WACCalculator:
    """
    Stateless service that applies inventory transactions.
    """

    def __init__(self, adjustment_zero_cost_for_gains: bool = None):
        """
        Parameters
        ----------
        adjustment_zero_cost_for_gains : bool or None
            True  -> ADJUSTMENT_IN adds quantity at zero cost.
            False -> ADJUSTMENT_IN adds at current average cost.
            None  -> use the policy from config.toml
        """
        if adjustment_zero_cost_for_gains is None:
            self.adjustment_zero_cost_for_gains = (
                settings.adjustment_cost_policy == "zero"
            )
        else:
            self.adjustment_zero_cost_for_gains = adjustment_zero_cost_for_gains

    def process_transaction(
        self, state: InventoryState, tx: Transaction
    ) -> Money | None:
        """
        Apply transaction to the inventory state.
        Returns COGS for sales, None otherwise.
        """
        if tx.tx_type.name == 'PURCHASE':
            state.add_purchase(tx.quantity, tx.total_price)
            return None
        elif tx.tx_type.name == 'SALE':
            cogs = state.apply_sale(tx.quantity)
            return cogs
        elif tx.tx_type.name == 'ADJUSTMENT_IN':
            state.apply_adjustment(
                tx.quantity, zero_cost=self.adjustment_zero_cost_for_gains
            )
            return None
        elif tx.tx_type.name == 'ADJUSTMENT_OUT':
            # negative delta
            state.apply_adjustment(
                Quantity(-abs(tx.quantity.value)), zero_cost=False
            )
            return None
        else:
            raise ValueError("Unknown transaction type")