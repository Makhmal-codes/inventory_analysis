# src/inventory_analytics/infrastructure/kpis/weekly_sales.py

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.calendar.jalali_adapter import start_of_week, get_week_of_month_name


class WeeklySalesSummary(IKPICalculator):
    def calculate(self, transactions: List[Transaction], products: List[Product], states=None) -> Dict[str, Any]:
        wac = WACCalculator()
        inventory = {}
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        weekly = defaultdict(lambda: {'qty_sold': Decimal(0), 'revenue': Decimal(0), 'profit': Decimal(0)})
        # store week_start as key, but also need a human‑readable name
        week_names = {}

        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if cogs is not None and tx.tx_type == TransactionType.SALE:
                week_start = start_of_week(tx.date)
                wk_key = str(week_start)
                if wk_key not in week_names:
                    # Compute week name using the week start date (or we can use the actual tx date)
                    week_names[wk_key] = get_week_of_month_name(week_start)  # or use tx.date
                weekly[wk_key]['qty_sold'] += tx.quantity.value
                weekly[wk_key]['revenue'] += tx.total_price.amount
                weekly[wk_key]['profit'] += (tx.total_price.amount - cogs.amount)

        result = {}
        for wk_key in sorted(weekly.keys()):
            stats = weekly[wk_key]
            result[wk_key] = {
                'week_start': wk_key,
                'week_name': week_names.get(wk_key, wk_key),
                'total_qty_sold': float(stats['qty_sold']),
                'total_revenue': float(stats['revenue']),
                'gross_profit': float(stats['profit'])
            }

        return {
            'Weekly Sales Summary': {
                'data': result,
                'meta': {
                    'money_columns': ['total_revenue', 'gross_profit']
                }
            }
        }