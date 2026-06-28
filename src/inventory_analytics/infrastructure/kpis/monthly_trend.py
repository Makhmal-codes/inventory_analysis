# src/inventory_analytics/infrastructure/kpis/monthly_trend.py

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...domain.models.value_objects.jalali_date import JalaliDate
from ...infrastructure.calendar.jalali_adapter import get_persian_month_name

class MonthlyTrend(IKPICalculator):
    def calculate(self,
                  transactions: List[Transaction],
                  products: List[Product],
                  states: dict = None) -> Dict[str, Any]:
        # 1. Process all transactions to get ending stock and last sale date
        wac = WACCalculator()
        inventory = {}
        last_sale_date = {}
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                last_sale_date[code] = None
            state = inventory[code]
            wac.process_transaction(state, tx)
            if tx.tx_type == TransactionType.SALE:
                last_sale_date[code] = tx.date

        # 2. Build sales per product per month
        sales_by_product_month = defaultdict(lambda: defaultdict(Decimal))
        months_set = set()
        for tx in transactions:
            if tx.tx_type == TransactionType.SALE:
                code = tx.product_code
                month_key = (tx.date.year, tx.date.month)
                sales_by_product_month[code][month_key] += tx.total_price.amount
                months_set.add(month_key)

        sorted_months = sorted(months_set)
        if not sorted_months:
            return {'Monthly Trend': {}}

        latest_month = sorted_months[-1]
        prev_month = sorted_months[-2] if len(sorted_months) >= 2 else None

        today = JalaliDate.today()

        result = {}
        for code in sorted(sales_by_product_month.keys()):
            product_name = next((p.name for p in products if p.code == code), code)
            latest_rev = sales_by_product_month[code].get(latest_month, Decimal(0))
            prev_rev = sales_by_product_month[code].get(prev_month, Decimal(0)) if prev_month else Decimal(0)

            change = latest_rev - prev_rev
            if prev_rev != 0:
                pct_change = (change / prev_rev) * 100
            else:
                pct_change = 100.0 if latest_rev > 0 else 0.0

            latest_month_name = f"{latest_month[0]} {get_persian_month_name(latest_month[1])}"
            prev_month_name = f"{prev_month[0]} {get_persian_month_name(prev_month[1])}" if prev_month else ""

            # Ending stock from inventory state
            state = inventory.get(code)
            ending_stock = float(state.quantity.value) if state else 0.0

            # Days since last sale
            if last_sale_date.get(code):
                days_since = (today.to_jdatetime() - last_sale_date[code].to_jdatetime()).days
            else:
                days_since = None  # never sold

            result[code] = {
                'product_code': code,
                'product_name': product_name,
                'current_month_revenue': float(latest_rev),
                'previous_month_revenue': float(prev_rev),
                'change': float(change),
                'change_%': round(float(pct_change), 1),
                'ending_stock': ending_stock,
                'days_since_last_sale': days_since if days_since is not None else ''
            }

        # TOTAL row
        total_latest = sum(v for product_sales in sales_by_product_month.values() for k, v in product_sales.items() if k == latest_month)
        total_prev = sum(v for product_sales in sales_by_product_month.values() for k, v in product_sales.items() if k == prev_month) if prev_month else Decimal(0)
        total_change = total_latest - total_prev
        total_pct = (total_change / total_prev * 100) if total_prev != 0 else (100.0 if total_latest > 0 else 0.0)
        total_stock = sum(float(s.quantity.value) for s in inventory.values())
        result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'current_month_revenue': float(total_latest),
            'previous_month_revenue': float(total_prev),
            'change': float(total_change),
            'change_%': round(float(total_pct), 1),
            'ending_stock': total_stock,
            'days_since_last_sale': ''
        }

        return {
            'Monthly Trend': {
                'data': result,
                'meta': {
                    'money_columns': ['current_month_revenue', 'previous_month_revenue', 'change'],
                    'change_column': 'change_%'
                }
            }
        }