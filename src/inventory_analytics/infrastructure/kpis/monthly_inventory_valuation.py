# src/inventory_analytics/infrastructure/kpis/monthly_inventory_valuation.py
"""
Monthly Inventory Valuation KPI.
For each product, shows the ending inventory quantity and total value
at the end of every Persian month in which the product had transactions.
Also shows total sold quantity and revenue in that month,
and the product's overall ABC class (by revenue) and Pareto class (by gross profit).
Rows are sorted by product code, then year and month.
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.calendar.jalali_adapter import get_persian_month_name
from ...infrastructure.config.settings import settings


class MonthlyInventoryValuation(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        # ---- 1. Compute overall per‑product revenue, gross profit, and monthly sales ----
        wac = WACCalculator()
        inventory = {}
        revenue_by_code = defaultdict(Decimal)
        profit_by_code = defaultdict(Decimal)
        monthly_sales_qty = defaultdict(lambda: defaultdict(Decimal))  # product -> (year, month) -> qty
        monthly_sales_rev = defaultdict(lambda: defaultdict(Decimal))  # product -> (year, month) -> revenue

        sorted_txs = sorted(
            transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day)
        )
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            state = inventory[code]
            cogs = wac.process_transaction(state, tx)

            if tx.tx_type == TransactionType.SALE:
                month_key = (tx.date.year, tx.date.month)
                monthly_sales_qty[code][month_key] += tx.quantity.value
                monthly_sales_rev[code][month_key] += tx.total_price.amount

                revenue_by_code[code] += tx.total_price.amount
                if cogs is not None:
                    profit_by_code[code] += (tx.total_price.amount - cogs.amount)

        # ---- 2. Classify products (ABC by revenue, Pareto by gross profit) ----
        def classify(values_dict, threshold_a, threshold_b):
            total = sum(values_dict.values())
            if total == 0:
                return {code: 'C' for code in values_dict}
            sorted_items = sorted(values_dict.items(), key=lambda x: x[1], reverse=True)
            cum = Decimal(0)
            classes = {}
            for code, val in sorted_items:
                cum += val
                pct = cum / total * 100
                if pct <= threshold_a:
                    classes[code] = 'A'
                elif pct <= threshold_b:
                    classes[code] = 'B'
                else:
                    classes[code] = 'C'
            return classes

        abc_classes = classify(revenue_by_code,
                               settings.abc_class_a_threshold,
                               settings.abc_class_b_threshold)
        pareto_classes = classify(profit_by_code,
                                  settings.abc_class_a_threshold,
                                  settings.abc_class_b_threshold)

        # ---- 3. Re‑run WAC to capture monthly inventory snapshots (second pass) ----
        inventory.clear()
        month_snapshots = defaultdict(dict)

        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            state = inventory[code]
            wac.process_transaction(state, tx)

            year_month = (tx.date.year, tx.date.month)
            # Save the ending state for this product for this month
            month_snapshots[year_month][code] = InventoryState(
                product_code=code,
                quantity=state.quantity,
                total_cost=state.total_cost,
            )

        # ---- 4. Build rows with sales columns and ABC / Pareto columns ----
        rows = []
        for (year, month), prod_dict in month_snapshots.items():
            month_name = get_persian_month_name(month)
            month_label = f"{year} {month_name}"
            for code, state in prod_dict.items():
                product_name = next(
                    (p.name for p in products if p.code == code), code
                )
                sold_qty = monthly_sales_qty[code].get((year, month), Decimal(0))
                sold_rev = monthly_sales_rev[code].get((year, month), Decimal(0))
                rows.append({
                    'product_code': code,
                    'product_name': product_name,
                    'month': month_label,
                    'quantity': float(state.quantity.value),
                    'total_value': float(state.total_cost.amount),
                    'sold_qty': float(sold_qty),
                    'sold_revenue': float(sold_rev),
                    'abc_class': abc_classes.get(code, 'C'),
                    'pareto_class': pareto_classes.get(code, 'C'),
                })

        # Sort by product_code, then year, then month
        def sort_key(row):
            parts = row['month'].split()
            y = int(parts[0])
            m_name = parts[1]
            for num, name in enumerate(
                ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
                 "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"], start=1
            ):
                if name == m_name:
                    m = num
                    break
            else:
                m = 0
            return (row['product_code'], y, m)

        rows.sort(key=sort_key)

        # ---- 5. Prepare output list of dicts ----
        result_list = []
        for row in rows:
            result_list.append({
                'product_code': row['product_code'],
                'product_name': row['product_name'],
                'month': row['month'],
                'quantity': row['quantity'],
                'total_value': row['total_value'],
                'sold_qty': row['sold_qty'],
                'sold_revenue': row['sold_revenue'],
                'abc_class': row['abc_class'],
                'pareto_class': row['pareto_class'],
            })

        meta = {
            'money_columns': ['total_value', 'sold_revenue'],
            'class_column_fills': [
                {
                    'column': 'abc_class',
                    'colors': {
                        'A': settings.green_fill,
                        'B': settings.yellow_fill,
                        'C': settings.red_fill
                    }
                },
                {
                    'column': 'pareto_class',
                    'colors': {
                        'A': settings.green_fill,
                        'B': settings.yellow_fill,
                        'C': settings.red_fill
                    }
                }
            ]
        }

        return {
            'Monthly Inventory Valuation': {
                'data': result_list,
                'meta': meta
            }
        }