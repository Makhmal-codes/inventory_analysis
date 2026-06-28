from decimal import Decimal
from ..models.transaction import Transaction
from ..models.inventory_state import InventoryState
from ..models.value_objects.money import Money

class ProfitCalculator:
    """Computes gross profit for a single sale transaction given COGS."""
    @staticmethod
    def calculate_sale_profit(sale: Transaction, cogs: Money) -> Money:
        return sale.total_price - cogs  # Sale revenue minus COGS