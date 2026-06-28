# src/inventory_analytics/infrastructure/kpis/weekday_quantity_intensity.py
"""
Weekday Quantity & Intensity Analysis KPI.
For each Persian weekday, calculates:
- Average daily quantity sold (units)
- Average daily revenue (IRR)
- Average sale intensity = avg revenue / avg quantity (average price per unit)
- Maximum and minimum daily quantity
- Maximum and minimum daily revenue
Days with zero revenue (store closed) are excluded.
Includes two bar charts: avg daily quantity and avg price per unit.
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product

# Persian weekdays in order (Saturday first)
WEEKDAYS_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]


class WeekdayQuantityIntensity(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # 1. Aggregate daily totals (quantity & revenue) for each date
        daily_qty = defaultdict(Decimal)   # date -> total quantity sold
        daily_rev = defaultdict(Decimal)   # date -> total revenue

        for tx in transactions:
            if tx.tx_type == TransactionType.SALE:
                daily_qty[tx.date] += tx.quantity.value
                daily_rev[tx.date] += tx.total_price.amount

        # 2. Group by Persian weekday – exclude days with zero revenue (closed)
        weekday_qty_list = defaultdict(list)
        weekday_rev_list = defaultdict(list)

        for date, rev in daily_rev.items():
            if rev <= 0:
                continue   # closed day
            jdt = date.to_jdatetime()
            wday = WEEKDAYS_FA[jdt.weekday()]
            weekday_qty_list[wday].append(daily_qty[date])
            weekday_rev_list[wday].append(daily_rev[date])

        # 3. Calculate statistics per weekday
        result = {}
        for wday in WEEKDAYS_FA:
            qty_vals = weekday_qty_list.get(wday, [])
            rev_vals = weekday_rev_list.get(wday, [])

            if qty_vals:
                avg_qty = sum(qty_vals) / len(qty_vals)
                avg_rev = sum(rev_vals) / len(rev_vals)
                max_qty = max(qty_vals)
                min_qty = min(qty_vals)
                max_rev = max(rev_vals)
                min_rev = min(rev_vals)
                # Average intensity = avg revenue / avg quantity (average price per unit)
                intensity = (avg_rev / avg_qty) if avg_qty != 0 else Decimal(0)
            else:
                avg_qty = Decimal(0)
                avg_rev = Decimal(0)
                max_qty = Decimal(0)
                min_qty = Decimal(0)
                max_rev = Decimal(0)
                min_rev = Decimal(0)
                intensity = Decimal(0)

            result[wday] = {
                'weekday': wday,
                'avg_daily_qty': float(avg_qty),
                'avg_daily_revenue': float(avg_rev),
                'avg_price_per_unit': float(intensity),
                'max_daily_qty': float(max_qty),
                'min_daily_qty': float(min_qty),
                'max_daily_revenue': float(max_rev),
                'min_daily_revenue': float(min_rev),
            }

        # 4. Meta: money columns, charts
        meta = {
            'money_columns': ['avg_daily_revenue', 'max_daily_revenue', 'min_daily_revenue'],
            'charts': [
                {
                    'type': 'bar',
                    'title': 'میانگین تعداد فروش روزانه بر اساس روز هفته',
                    'y_axis': 'Avg Quantity',
                    'data_col': 'avg_daily_qty',
                    'position': 'J2'
                },
                {
                    'type': 'bar',
                    'title': 'میانگین قیمت واحد (شدت فروش)',
                    'y_axis': 'Price per Unit (IRR)',
                    'data_col': 'avg_price_per_unit',
                    'position': 'J20'
                }
            ]
        }

        return {
            'Weekday Quantity & Intensity': {
                'data': result,
                'meta': meta
            }
        }