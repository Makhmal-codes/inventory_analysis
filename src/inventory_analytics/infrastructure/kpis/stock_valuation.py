# src/inventory_analytics/infrastructure/kpis/stock_valuation.py
"""
Stock Valuation Summary KPI.
Displays current stock quantity, average cost per unit (WAC), and total value per product.
Useful for a quick financial snapshot of all inventory on hand.
"""

from typing import List, Dict, Any
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState


class StockValuation(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None
    ) -> Dict[str, Any]:
        """
        Process all transactions to obtain ending inventory state,
        then build a valuation table with quantity, average unit cost, and total value.
        """
        wac = WACCalculator()
        inventory = {}
        sorted_txs = sorted(
            transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day)
        )
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            wac.process_transaction(inventory[code], tx)

        result = {}
        total_value = Decimal(0)
        total_qty = Decimal(0)

        for code, state in inventory.items():
            qty = state.quantity.value
            avg_cost = state.average_cost.amount
            total = state.total_cost.amount
            product_name = next((p.name for p in products if p.code == code), code)
            result[code] = {
                'product_code': code,
                'product_name': product_name,
                'quantity': float(qty),
                'avg_cost_per_unit': float(avg_cost),
                'total_value': float(total)
            }
            total_qty += qty
            total_value += total

        # Overall average cost
        overall_avg_cost = (total_value / total_qty) if total_qty > 0 else Decimal(0)
        result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'quantity': float(total_qty),
            'avg_cost_per_unit': float(overall_avg_cost),
            'total_value': float(total_value)
        }

        return {
            'Stock Valuation': {
                'data': result,
                'meta': {
                    'money_columns': ['avg_cost_per_unit', 'total_value']
                }
            }
        }