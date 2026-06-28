# src/inventory_analytics/infrastructure/kpis/weekday_sales_analysis.py
"""
Weekday Sales Analysis KPI.
Groups every single date with sales by its Persian weekday name,
calculates average, maximum, and minimum daily total revenue,
and adds three bar charts to the sheet.
Days with zero revenue (store closed) are excluded.
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.models.value_objects.jalali_date import JalaliDate
from ...infrastructure.calendar.jalali_adapter import start_of_week

# Persian weekdays in order (Saturday = first day of Persian week)
WEEKDAYS_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
WEEKDAY_INDEX = {name: i for i, name in enumerate(WEEKDAYS_FA)}


class WeekdaySalesAnalysis(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # 1. Sum revenue per exact date (only sales)
        daily_revenue = defaultdict(Decimal)  # date -> total revenue
        for tx in transactions:
            if tx.tx_type == TransactionType.SALE:
                daily_revenue[tx.date] += tx.total_price.amount

        # 2. Group by Persian weekday, but exclude days with zero revenue
        weekday_revenues = defaultdict(list)  # weekday name -> list of daily revenues
        for date, rev in daily_revenue.items():
            if rev <= 0:
                continue   # skip closed days (should not happen if rev >0)
            jdt = date.to_jdatetime()
            weekday_name = WEEKDAYS_FA[jdt.weekday()]  # 0=Shanbe, 6=Jome
            weekday_revenues[weekday_name].append(rev)

        # 3. Calculate statistics per weekday
        result = {}
        for idx, wday in enumerate(WEEKDAYS_FA):
            rev_list = weekday_revenues.get(wday, [])
            if rev_list:
                avg = sum(rev_list) / len(rev_list)
                max_rev = max(rev_list)
                min_rev = min(rev_list)
            else:
                avg = Decimal(0)
                max_rev = Decimal(0)
                min_rev = Decimal(0)
            # Use keys without spaces for easy chart reference
            result[wday] = {
                'weekday': wday,
                'avg_daily_revenue': float(avg),
                'max_daily_revenue': float(max_rev),
                'min_daily_revenue': float(min_rev),
            }

        # 4. Meta with chart definitions
        meta = {
            'money_columns': ['avg_daily_revenue', 'max_daily_revenue', 'min_daily_revenue'],
            'charts': [
                {
                    'type': 'bar',
                    'title': 'میانگین فروش روزانه بر اساس روز هفته',
                    'y_axis': 'Avg Revenue',
                    'data_col': 'avg_daily_revenue',
                    'position': 'E2'              # top‑left cell where chart is placed
                },
                {
                    'type': 'bar',
                    'title': 'حداکثر فروش روزانه بر اساس روز هفته',
                    'y_axis': 'Max Revenue',
                    'data_col': 'max_daily_revenue',
                    'position': 'E20'             # shifted down to avoid overlap
                },
                {
                    'type': 'bar',
                    'title': 'حداقل فروش روزانه بر اساس روز هفته',
                    'y_axis': 'Min Revenue',
                    'data_col': 'min_daily_revenue',
                    'position': 'E38'
                }
            ]
        }

        return {
            'Weekday Sales Analysis': {
                'data': result,
                'meta': meta
            }
        }