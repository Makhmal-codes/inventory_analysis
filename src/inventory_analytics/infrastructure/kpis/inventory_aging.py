# src/inventory_analytics/infrastructure/kpis/inventory_aging.py
"""
Inventory Aging Buckets KPI – FIFO-based calculation.
Bucket boundaries are defined in config.toml.
"""

from typing import List, Dict, Any
from collections import defaultdict, deque
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.models.value_objects.jalali_date import JalaliDate
from ...infrastructure.config.settings import settings


class InventoryAgingBuckets(IKPICalculator):
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None,
    ) -> Dict[str, Any]:
        sorted_txs = sorted(
            transactions,
            key=lambda tx: (tx.date.year, tx.date.month, tx.date.day),
        )
        if not sorted_txs:
            return {'Inventory Aging Buckets': []}

        today = JalaliDate.today()
        lots = defaultdict(deque)  # product_code -> deque of (purchase_date, qty)

        # --- FIFO processing ---
        for tx in sorted_txs:
            code = tx.product_code
            if tx.tx_type == TransactionType.PURCHASE:
                lots[code].append((tx.date, tx.quantity.value))
            elif tx.tx_type == TransactionType.SALE:
                qty_to_sell = tx.quantity.value
                while qty_to_sell > 0 and lots[code]:
                    oldest_date, oldest_qty = lots[code][0]
                    if oldest_qty <= qty_to_sell:
                        qty_to_sell -= oldest_qty
                        lots[code].popleft()
                    else:
                        lots[code][0] = (oldest_date, oldest_qty - qty_to_sell)
                        qty_to_sell = Decimal(0)

        # --- Build bucket table using configurable boundaries ---
        bucket_names = [bucket["name"] for bucket in settings.aging_buckets]
        bucket_max_days = [bucket["max_days"] for bucket in settings.aging_buckets]

        result_rows = []
        for code, lot_list in sorted(lots.items()):
            if not lot_list:
                continue
            product_name = next(
                (p.name for p in products if p.code == code), code
            )
            total_stock = Decimal(0)
            bucket_values = {name: Decimal(0) for name in bucket_names}

            for purchase_date, qty in lot_list:
                days_old = (today.to_jdatetime() - purchase_date.to_jdatetime()).days
                total_stock += qty
                # place into first matching bucket
                for idx, max_days in enumerate(bucket_max_days):
                    if days_old <= max_days:
                        bucket_values[bucket_names[idx]] += qty
                        break

            if total_stock > 0:
                row = {
                    'product_code': code,
                    'product_name': product_name,
                    'total_stock': float(total_stock),
                }
                for name in bucket_names:
                    row[name] = float(bucket_values[name])
                result_rows.append(row)

        result_rows.sort(key=lambda r: r['total_stock'], reverse=True)
        return {
            'Inventory Aging Buckets': {
                'data': result_rows,
                'meta': {}
            }
        }