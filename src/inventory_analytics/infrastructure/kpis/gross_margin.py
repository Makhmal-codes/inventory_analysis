# src/inventory_analytics/infrastructure/kpis/gross_margin.py

from typing import List, Dict, Any
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState

class GrossMarginPercentage(IKPICalculator):
    def calculate(self,
                  transactions: List[Transaction],
                  products: List[Product],
                  states: dict = None) -> Dict[str, Any]:
        wac = WACCalculator()
        inventory = {}
        revenue_acc = {}
        cogs_acc = {}

        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                revenue_acc[code] = Decimal(0)
                cogs_acc[code] = Decimal(0)

            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if tx.tx_type == TransactionType.SALE:
                revenue_acc[code] += tx.total_price.amount
                if cogs is not None:
                    cogs_acc[code] += cogs.amount

        result = {}
        total_revenue = Decimal(0)
        total_cogs = Decimal(0)

        for code in sorted(inventory.keys(), key=lambda c: revenue_acc.get(c, Decimal(0)), reverse=True):
            rev = revenue_acc.get(code, Decimal(0))
            cost = cogs_acc.get(code, Decimal(0))
            if rev > 0:
                margin = (rev - cost) / rev * 100
            else:
                margin = 0.0
            product_name = next((p.name for p in products if p.code == code), code)
            result[code] = {
                'product_code': code,
                'product_name': product_name,
                'revenue': float(rev),
                'gross_profit': float(rev - cost),
                'gross_margin_%': round(float(margin), 1)
            }
            total_revenue += rev
            total_cogs += cost

        # TOTAL row
        overall_margin = ((total_revenue - total_cogs) / total_revenue * 100) if total_revenue > 0 else 0.0
        result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'revenue': float(total_revenue),
            'gross_profit': float(total_revenue - total_cogs),
            'gross_margin_%': round(float(overall_margin), 1)
        }

        return {
            'Gross Margin %': {
                'data': result,
                'meta': {
                    'money_columns': ['revenue', 'gross_profit'],
                    'color_scale': {
                        'column': 'gross_margin_%',
                        'min_color': 'FF0000',
                        'max_color': '00FF00'
                    }
                }
            }
        }