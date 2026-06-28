# src/inventory_analytics/infrastructure/kpis/inventory_turnover.py
"""
Inventory Turnover & Days Inventory Outstanding KPI.
Assumes beginning stock is zero (configurable via config.toml).
"""

from typing import List, Dict, Any
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...domain.models.value_objects.jalali_date import JalaliDate
from ...infrastructure.config.settings import settings


class InventoryTurnoverDIO(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        sorted_txs = sorted(
            transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day)
        )
        if not sorted_txs:
            return {'Inventory Turnover & DIO': {}}

        wac = WACCalculator()
        inventory = {}
        cogs_acc = {}
        total_qty_sold_acc = {}
        first_purchase_date = {}
        first_sale_date = {}
        last_date = {}

        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                cogs_acc[code] = Decimal(0)
                total_qty_sold_acc[code] = Decimal(0)
                first_purchase_date[code] = None
                first_sale_date[code] = None
                last_date[code] = tx.date

            state = inventory[code]
            if last_date[code] is None or tx.date > last_date[code]:
                last_date[code] = tx.date

            if tx.tx_type == TransactionType.PURCHASE:
                if first_purchase_date[code] is None:
                    first_purchase_date[code] = tx.date
                wac.process_transaction(state, tx)
            elif tx.tx_type == TransactionType.SALE:
                if first_sale_date[code] is None:
                    first_sale_date[code] = tx.date
                cogs = wac.process_transaction(state, tx)
                cogs_acc[code] += cogs.amount
                total_qty_sold_acc[code] += tx.quantity.value
            else:
                wac.process_transaction(state, tx)

        today = JalaliDate.today()
        result = {}
        total_ending = Decimal(0)
        total_cogs = Decimal(0)
        total_stocks_available = Decimal(0)

        for code, state in inventory.items():
            ending_val = state.total_cost.amount
            total_cogs_product = cogs_acc.get(code, Decimal(0))
            ending_qty = state.quantity.value
            total_qty_sold = total_qty_sold_acc.get(code, Decimal(0))

            # Date calculations
            if last_date[code] is not None:
                j_last = last_date[code].to_jdatetime()
                j_first = (
                    first_purchase_date[code]
                    if first_purchase_date[code]
                    else first_sale_date[code]
                )
                if j_first is None:
                    j_first = j_last
                else:
                    j_first = j_first.to_jdatetime()
                product_days = (j_last - j_first).days + 1
                j_first_in = (
                    first_purchase_date[code].to_jdatetime()
                    if first_purchase_date[code]
                    else j_first
                )
                period_days = (j_last - j_first_in).days + 1
                days_since_last = (today.to_jdatetime() - j_last).days
            else:
                product_days = 1
                period_days = 1
                days_since_last = 0

            # Turnover & DIO (value-based)
            if settings.beginning_stock_is_zero:
                avg_inv = ending_val / Decimal(2)
            else:
                # Future: use actual beginning stock
                avg_inv = ending_val / Decimal(2)  # placeholder

            if avg_inv > 0 and total_cogs_product > 0:
                turnover = float(total_cogs_product / avg_inv)
                dio = float(
                    (avg_inv / total_cogs_product) * Decimal(product_days)
                )
            else:
                turnover = 0.0
                dio = 0.0

            # Days coverage (quantity-based)
            if total_qty_sold > 0 and product_days > 0:
                daily_sales_qty = total_qty_sold / Decimal(product_days)
                if daily_sales_qty > 0:
                    days_coverage = float(ending_qty / daily_sales_qty)
                else:
                    days_coverage = 0.0
            else:
                days_coverage = 0.0

            product_name = next(
                (p.name for p in products if p.code == code), code
            )

            result[code] = {
                'product_code': code,
                'product_name': product_name,
                'turnover': round(turnover, 2),
                'days_outstanding': round(dio, 1),
                'first_in_date': (
                    str(first_purchase_date[code])
                    if first_purchase_date[code]
                    else ''
                ),
                'first_sell_date': (
                    str(first_sale_date[code])
                    if first_sale_date[code]
                    else ''
                ),
                'last_activity_date': (
                    str(last_date[code]) if last_date[code] else ''
                ),
                'period_days': period_days,
                'days_since_last_activity': days_since_last,
                'days_coverage': round(days_coverage, 1),
                'stocks_available': float(ending_qty),
            }

            total_ending += ending_val
            total_cogs += total_cogs_product
            total_stocks_available += ending_qty

        # Overall summary
        overall_avg = total_ending / Decimal(2)
        if overall_avg > 0 and total_cogs > 0:
            global_first = sorted_txs[0].date.to_jdatetime()
            global_last = sorted_txs[-1].date.to_jdatetime()
            global_days = (global_last - global_first).days + 1
            overall_turnover = float(total_cogs / overall_avg)
            overall_dio = float(
                (overall_avg / total_cogs) * Decimal(global_days)
            )
        else:
            overall_turnover = 0.0
            overall_dio = 0.0

        result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'turnover': round(overall_turnover, 2),
            'days_outstanding': round(overall_dio, 1),
            'first_in_date': '',
            'first_sell_date': '',
            'last_activity_date': '',
            'period_days': global_days,
            'days_since_last_activity': '',
            'days_coverage': '',
            'stocks_available': float(total_stocks_available),
        }

        return {
            'Inventory Turnover & DIO': {
                'data': result,
                'meta': {
                    'money_columns': ['turnover']
                }
            }
        }