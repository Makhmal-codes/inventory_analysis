# src/inventory_analytics/infrastructure/kpis/group_aging.py
"""
Group-level inventory aging summary.
Calls the product-level InventoryAgingBuckets KPI and aggregates results per group.
Uses the same aging buckets as the product-level KPI.
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...infrastructure.config.settings import settings
from ...infrastructure.utils.product_grouper import ProductGrouper


class GroupAgingBuckets(IKPICalculator):
    def calculate(self, transactions, products, states=None):
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        if not sorted_txs:
            return {
                'Group Aging': {
                    'data': [],
                    'meta': {}
                }
            }

        grouper = ProductGrouper()

        # Call the product-level aging KPI
        from ...infrastructure.kpis.inventory_aging import InventoryAgingBuckets
        aging_kpi = InventoryAgingBuckets()
        product_result = aging_kpi.calculate(transactions, products)

        # Extract the list of rows from the new format
        product_sheet = product_result.get('Inventory Aging Buckets', {})
        if isinstance(product_sheet, dict):
            rows = product_sheet.get('data', [])
        else:
            rows = product_sheet  # fallback

        bucket_names = [b['name'] for b in settings.aging_buckets]
        group_buckets = defaultdict(lambda: defaultdict(Decimal))

        for row in rows:
            code = row['product_code']
            group = grouper.get_group(code)
            group_name = group.name
            group_buckets[group_name]['total_stock'] += Decimal(str(row['total_stock']))
            for bname in bucket_names:
                group_buckets[group_name][bname] += Decimal(str(row[bname]))

        result_rows = []
        for group_name, data in sorted(group_buckets.items()):
            row = {'group_name': group_name}
            for key in ['total_stock'] + bucket_names:
                row[key] = float(data[key])
            result_rows.append(row)

        result_rows.sort(key=lambda r: r['total_stock'], reverse=True)

        return {
            'Group Aging': {
                'data': result_rows,
                'meta': {}
            }
        }