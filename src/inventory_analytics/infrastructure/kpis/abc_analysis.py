# src/inventory_analytics/infrastructure/kpis/abc_analysis.py
"""
ABC Analysis (Pareto classification) based on revenue.
Classification thresholds come from config.toml.
"""

from typing import List, Dict, Any
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...infrastructure.config.settings import settings


class ABCAnalysis(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # Total revenue per product
        revenue_by_code = {}
        for tx in transactions:
            if tx.tx_type == TransactionType.SALE:
                code = tx.product_code
                revenue_by_code[code] = (
                    revenue_by_code.get(code, Decimal(0)) + tx.total_price.amount
                )

        if not revenue_by_code:
            return {'ABC Analysis': {}}

        total_revenue = sum(revenue_by_code.values())
        sorted_items = sorted(revenue_by_code.items(), key=lambda x: x[1], reverse=True)

        cumulative = Decimal(0)
        abc_result = {}
        for code, rev in sorted_items:
            cumulative += rev
            pct = cumulative / total_revenue * 100

            # --- Use configurable thresholds ---
            if pct <= settings.abc_class_a_threshold:
                abc_class = 'A'
            elif pct <= settings.abc_class_b_threshold:
                abc_class = 'B'
            else:
                abc_class = 'C'

            product_name = next(
                (p.name for p in products if p.code == code), code
            )
            abc_result[code] = {
                'product_code': code,
                'product_name': product_name,
                'revenue': float(rev),
                'revenue_share_%': round(float(rev / total_revenue * 100), 1),
                'cumulative_%': round(float(pct), 1),
                'abc_class': abc_class,
            }

        # Total row
        abc_result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'revenue': float(total_revenue),
            'revenue_share_%': 100.0,
            'cumulative_%': 100.0,
            'abc_class': '',
        }

        return {
            'ABC Analysis': {
                'data': abc_result,
                'meta': {
                    'money_columns': ['revenue'],
                    'class_column_fill': {
                        'column': 'abc_class',
                        'colors': {
                            'A': settings.green_fill,
                            'B': settings.yellow_fill,
                            'C': settings.red_fill
                        }
                    }
                }
            }
        }