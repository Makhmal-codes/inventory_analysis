from decimal import Decimal
from typing import List, Dict, Any
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState

class GrossProfitWAC(IKPICalculator):
    def calculate(self, transactions: List[Transaction], products: List[Product], states: dict = None) -> Dict[str, Any]:
        # states is unused because we recompute for all transactions sequentially
        wac = WACCalculator(adjustment_zero_cost_for_gains=True)
        inventory = {}
        profit_by_product = {}
        # Sort transactions by date
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if cogs is not None and tx.tx_type == TransactionType.SALE:
                profit = tx.total_price.amount - cogs.amount
                if code not in profit_by_product:
                    profit_by_product[code] = Decimal(0)
                profit_by_product[code] += profit

        result = {}
        for code, profit_amount in profit_by_product.items():
            product_name = next((p.name for p in products if p.code == code), code)
            result[code] = {
                'product_name': product_name,
                'gross_profit': float(profit_amount)
            }
        return {
            'Gross Profit by WAC': {
                'data': result,
                'meta': {
                    'money_columns': ['gross_profit']
                }
            }
        }