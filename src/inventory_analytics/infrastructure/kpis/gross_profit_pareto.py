# src/inventory_analytics/infrastructure/kpis/gross_profit_pareto.py
"""
Gross Profit Pareto Analysis – classifies products by their contribution to total gross profit.
Thresholds are taken from config.toml.
"""

from typing import List, Dict, Any
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.config.settings import settings


class GrossProfitPareto(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # --- Compute gross profit per product (WAC-based) ---
        wac = WACCalculator()
        inventory = {}
        profit_acc = {}

        sorted_txs = sorted(
            transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day)
        )
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                profit_acc[code] = Decimal(0)

            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if cogs is not None and tx.tx_type == TransactionType.SALE:
                profit = tx.total_price.amount - cogs.amount
                profit_acc[code] += profit

        sorted_items = sorted(profit_acc.items(), key=lambda x: x[1], reverse=True)
        if not sorted_items:
            return {'Gross Profit Pareto': {}}

        total_profit = sum(item[1] for item in sorted_items)
        cumulative = Decimal(0)
        result = {}

        for code, profit in sorted_items:
            cumulative += profit
            pct = cumulative / total_profit * 100

            # --- Apply configurable ABC thresholds ---
            if pct <= settings.abc_class_a_threshold:
                pareto_class = 'A'
            elif pct <= settings.abc_class_b_threshold:
                pareto_class = 'B'
            else:
                pareto_class = 'C'

            product_name = next(
                (p.name for p in products if p.code == code), code
            )
            result[code] = {
                'product_code': code,
                'product_name': product_name,
                'gross_profit': float(profit),
                'percent_of_total': round(
                    float(profit / total_profit * 100), 2
                ),
                'cumulative_%': round(float(pct), 2),
                'pareto_class': pareto_class,
            }

        # Total row
        result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'gross_profit': float(total_profit),
            'percent_of_total': 100.0,
            'cumulative_%': 100.0,
            'pareto_class': '',
        }

        return {
            'Gross Profit Pareto': {
                'data': result,
                'meta': {
                    'money_columns': ['gross_profit'],
                    'class_column_fill': {
                        'column': 'pareto_class',
                        'colors': {
                            'A': settings.green_fill,
                            'B': settings.yellow_fill,
                            'C': settings.red_fill
                        }
                    }
                }
            }
        }