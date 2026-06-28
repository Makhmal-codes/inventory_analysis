# src/inventory_analytics/infrastructure/kpis/monthly_gross_profit.py

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType   # <-- added TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.calendar.jalali_adapter import get_persian_month_name


class MonthlyGrossProfit(IKPICalculator):
    def calculate(self, transactions: List[Transaction], products: List[Product], states=None) -> Dict[str, Any]:
        wac = WACCalculator()
        inventory = {}
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        monthly_profit = defaultdict(Decimal)

        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if cogs is not None and tx.tx_type == TransactionType.SALE:
                profit = tx.total_price.amount - cogs.amount
                month_key = (tx.date.year, tx.date.month)
                monthly_profit[month_key] += profit

        result = {}
        for (year, month), profit_amount in sorted(monthly_profit.items()):
            month_name = get_persian_month_name(month)
            label = f"{year} {month_name}"
            result[label] = {
                'year': year,
                'month': month,
                'month_name': month_name,
                'gross_profit': float(profit_amount)
            }

        return {
            'Monthly Gross Profit': {
                'data': result,
                'meta': {
                    'money_columns': ['gross_profit']
                }
            }
        }