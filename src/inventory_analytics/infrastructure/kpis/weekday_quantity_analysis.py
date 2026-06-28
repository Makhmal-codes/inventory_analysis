# src/inventory_analytics/infrastructure/kpis/weekday_quantity_analysis.py
"""
Weekday Quantity & Intensity Analysis KPI.
For each Persian weekday, calculates:
- Average daily quantity sold (excluding closed days)
- Max and min daily quantity
- Average sale intensity = total quantity / total transactions (units per purchase)
Includes two bar charts on the sheet.
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product

# Persian weekdays in order (Saturday first)
WEEKDAYS_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
WEEKDAY_INDEX = {name: i for i, name in enumerate(WEEKDAYS_FA)}


class WeekdayQuantityAnalysis(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # 1. Aggregate daily quantity and transaction count per date
        daily_qty = defaultdict(Decimal)   # date -> total quantity sold
        daily_txns = defaultdict(int)      # date -> number of sale transactions

        for tx in transactions:
            if tx.tx_type == TransactionType.SALE:
                daily_qty[tx.date] += tx.quantity.value
                daily_txns[tx.date] += 1

        # 2. Group by Persian weekday (exclude days with zero quantity)
        weekday_qty_lists = defaultdict(list)    # weekday -> list of daily quantities
        weekday_txn_lists = defaultdict(list)    # weekday -> list of daily transaction counts

        for date, qty in daily_qty.items():
            if qty <= 0:
                continue
            jdt = date.to_jdatetime()
            wday = WEEKDAYS_FA[jdt.weekday()]
            weekday_qty_lists[wday].append(qty)
            weekday_txn_lists[wday].append(daily_txns[date])

        # 3. Calculate statistics per weekday
        result = {}
        for wday in WEEKDAYS_FA:
            qty_list = weekday_qty_lists.get(wday, [])
            txn_list = weekday_txn_lists.get(wday, [])

            if qty_list:
                avg_qty = sum(qty_list) / len(qty_list)
                max_qty = max(qty_list)
                min_qty = min(qty_list)
                # Intensity = total quantity / total transactions across all days for this weekday
                total_qty = sum(qty_list)
                total_txns = sum(txn_list)
                intensity = (total_qty / total_txns) if total_txns > 0 else Decimal(0)
            else:
                avg_qty = Decimal(0)
                max_qty = Decimal(0)
                min_qty = Decimal(0)
                intensity = Decimal(0)

            result[wday] = {
                'weekday': wday,
                'avg_daily_qty': float(avg_qty),
                'max_daily_qty': float(max_qty),
                'min_daily_qty': float(min_qty),
                'avg_units_per_sale': float(intensity),
            }

        # 4. Meta with two charts: avg daily quantity and avg intensity
        meta = {
            'money_columns': [],   # quantities, not money
            'charts': [
                {
                    'type': 'bar',
                    'title': 'میانگین تعداد فروش روزانه بر اساس روز هفته',
                    'y_axis': 'Avg Quantity',
                    'data_col': 'avg_daily_qty',
                    'position': 'F2'
                },
                {
                    'type': 'bar',
                    'title': 'میانگین تعداد در هر فاکتور (شدت فروش)',
                    'y_axis': 'Units per Sale',
                    'data_col': 'avg_units_per_sale',
                    'position': 'F20'
                }
            ]
        }

        return {
            'Weekday Quantity & Intensity': {
                'data': result,
                'meta': meta
            }
        }