from typing import List, Dict, Any
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState

class EndingInventory(IKPICalculator):
    def calculate(self,
                  transactions: List[Transaction],
                  products: List[Product],
                  states: dict = None) -> Dict[str, Any]:
        """Return a table of ending inventory per product."""
        # Sort transactions by date and process sequentially
        wac = WACCalculator(adjustment_zero_cost_for_gains=True)
        inventory = {}
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            wac.process_transaction(inventory[code], tx)

        # Build result: product_code -> {product_name, quantity, avg_cost, total_value}
        result = {}
        for code, state in inventory.items():
            product_name = next((p.name for p in products if p.code == code), code)
            result[code] = {
                'product_name': product_name,
                'quantity': float(state.quantity.value),
                'avg_cost': float(state.average_cost.amount),
                'total_value': float(state.total_cost.amount)
            }

        return {
            'Ending Inventory': {
                'data': result,
                'meta': {
                    'money_columns': ['avg_cost', 'total_value']
                }
            }
        }