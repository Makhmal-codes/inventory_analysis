# src/inventory_analytics/infrastructure/kpis/monthly_top_sellers.py
"""
Monthly Top Sellers KPI – shows the top N products by revenue each month.
N is defined in config.toml (monthly_top_sellers_count).
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...infrastructure.calendar.jalali_adapter import get_persian_month_name
from ...infrastructure.config.settings import settings


class MonthlyTopSellers(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # Sum revenue per product per month
        month_product_rev = defaultdict(lambda: defaultdict(Decimal))
        for tx in transactions:
            if tx.tx_type == TransactionType.SALE:
                month_key = (tx.date.year, tx.date.month)
                month_product_rev[month_key][tx.product_code] += tx.total_price.amount

        top_n = settings.monthly_top_sellers_count
        result_rows = []
        for month_key in sorted(month_product_rev.keys()):
            year, month = month_key
            month_name = get_persian_month_name(month)
            month_label = f"{year} {month_name}"
            products_in_month = month_product_rev[month_key]
            sorted_products = sorted(
                products_in_month.items(), key=lambda x: x[1], reverse=True
            )[:top_n]
            for rank, (code, rev) in enumerate(sorted_products, start=1):
                product_name = next(
                    (p.name for p in products if p.code == code), code
                )
                result_rows.append({
                    'month': month_label,
                    'product_code': code,
                    'product_name': product_name,
                    'revenue': float(rev),
                    'rank': rank,
                })

        return {
            'Monthly Top Sellers': {
                'data': result_rows,
                'meta': {
                    'money_columns': ['revenue'],
                    'bold_first_row_each_month': 'month'
                }
            }
        }