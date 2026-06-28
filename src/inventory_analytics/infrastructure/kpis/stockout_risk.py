# src/inventory_analytics/infrastructure/kpis/stockout_risk.py
"""
Stockout Risk Indicator KPI.
Uses config.toml to define coverage thresholds for 'urgent' and 'reorder'.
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


class StockoutRisk(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        wac = WACCalculator()
        inventory = {}
        qty_sold_acc = {}
        last_sale_date = {}

        sorted_txs = sorted(
            transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day)
        )
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                qty_sold_acc[code] = Decimal(0)
                last_sale_date[code] = None

            state = inventory[code]
            wac.process_transaction(state, tx)
            if tx.tx_type == TransactionType.SALE:
                qty_sold_acc[code] += tx.quantity.value
                last_sale_date[code] = tx.date

        today = JalaliDate.today()
        result = {}

        for code, state in inventory.items():
            ending_qty = state.quantity.value
            total_sold = qty_sold_acc.get(code, Decimal(0))

            # compute days coverage using product-specific activity period
            first_purchase_date = None
            last_activity = None
            for tx in sorted_txs:
                if tx.product_code == code:
                    if (
                        first_purchase_date is None
                        and tx.tx_type == TransactionType.PURCHASE
                    ):
                        first_purchase_date = tx.date
                    if last_activity is None or tx.date > last_activity:
                        last_activity = tx.date
            if last_activity is None:
                last_activity = today

            j_first = (
                first_purchase_date.to_jdatetime()
                if first_purchase_date
                else last_activity.to_jdatetime()
            )
            j_last = last_activity.to_jdatetime()
            activity_days = (j_last - j_first).days + 1

            if total_sold > 0 and activity_days > 0:
                daily_sales = total_sold / Decimal(activity_days)
                if daily_sales > 0:
                    days_coverage = float(ending_qty / daily_sales)
                else:
                    days_coverage = None
            else:
                days_coverage = None

            # --- Risk classification using configurable thresholds ---
            if days_coverage is None:
                risk = 'unknown'
            elif days_coverage <= settings.stockout_urgent_threshold:
                risk = 'urgent'
            elif days_coverage <= settings.stockout_reorder_threshold:
                risk = 'reorder'
            else:
                risk = 'safe'

            product_name = next(
                (p.name for p in products if p.code == code), code
            )
            result[code] = {
                'product_code': code,
                'product_name': product_name,
                'ending_stock': float(ending_qty),
                'days_coverage': (
                    round(days_coverage, 1) if days_coverage is not None else ''
                ),
                'stockout_risk': risk,
            }

        # Total row
        total_stock = sum(float(s.quantity.value) for s in inventory.values())
        total_sold_all = sum(float(v) for v in qty_sold_acc.values())
        if sorted_txs:
            global_first = sorted_txs[0].date.to_jdatetime()
            global_last = sorted_txs[-1].date.to_jdatetime()
            global_days = (global_last - global_first).days + 1
            total_daily_sales = (
                total_sold_all / global_days if global_days > 0 else 0
            )
            overall_cov = (
                (total_stock / total_daily_sales) if total_daily_sales > 0 else 0
            )
        else:
            overall_cov = 0

        overall_risk = (
            'urgent'
            if overall_cov <= settings.stockout_urgent_threshold
            else (
                'reorder'
                if overall_cov <= settings.stockout_reorder_threshold
                else 'safe'
            )
        )
        result['**TOTAL**'] = {
            'product_code': '',
            'product_name': 'کل (Total)',
            'ending_stock': total_stock,
            'days_coverage': round(overall_cov, 1),
            'stockout_risk': overall_risk,
        }

        return {
            'Stockout Risk': {
                'data': result,
                'meta': {
                    'highlight_rows': {
                        'column': 'stockout_risk',
                        'values': {
                            'urgent': {'fill': settings.red_fill},
                            'reorder': {'fill': settings.yellow_fill},
                            'safe': {'fill': settings.green_fill},
                            'unknown': {'fill': settings.grey_fill}
                        }
                    }
                }
            }
        }