# src/inventory_analytics/infrastructure/kpis/group_stockout_risk.py
"""
Group-level stockout risk summary.
Counts products per group in each risk category.
"""

from typing import List, Dict, Any
from collections import defaultdict
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction
from ...domain.models.product import Product
from ...infrastructure.kpis.stockout_risk import StockoutRisk
from ...infrastructure.utils.product_grouper import ProductGrouper


class GroupStockoutRisk(IKPICalculator):
    def calculate(self, transactions, products, states=None):
        grouper = ProductGrouper()

        # Call the product-level stockout risk KPI
        risk_kpi = StockoutRisk()
        risk_result = risk_kpi.calculate(transactions, products)

        # Extract the risk data from the new format
        risk_sheet = risk_result.get('Stockout Risk', {})
        if isinstance(risk_sheet, dict):
            risk_data = risk_sheet.get('data', {})
        else:
            risk_data = risk_sheet  # fallback

        group_counts = defaultdict(lambda: {
            'urgent': 0, 'reorder': 0, 'safe': 0, 'unknown': 0,
            'total_stock': 0.0
        })

        for code, vals in risk_data.items():
            if code == '**TOTAL**':
                continue
            group = grouper.get_group(code)
            gname = group.name
            risk = vals.get('stockout_risk', 'unknown')
            group_counts[gname][risk] += 1
            group_counts[gname]['total_stock'] += vals.get('ending_stock', 0)

        result = {}
        sorted_groups = sorted(group_counts.keys())
        for idx, gname in enumerate(sorted_groups, start=1):
            d = group_counts[gname]
            result[f"G{idx:03d}"] = {
                'group_name': gname,
                'urgent_count': d['urgent'],
                'reorder_count': d['reorder'],
                'safe_count': d['safe'],
                'total_stock_qty': d['total_stock']
            }

        # TOTAL row
        total_urgent = sum(d['urgent'] for d in group_counts.values())
        total_reorder = sum(d['reorder'] for d in group_counts.values())
        total_safe = sum(d['safe'] for d in group_counts.values())
        total_stock_all = sum(d['total_stock'] for d in group_counts.values())
        result['**TOTAL**'] = {
            'group_name': 'کل',
            'urgent_count': total_urgent,
            'reorder_count': total_reorder,
            'safe_count': total_safe,
            'total_stock_qty': total_stock_all
        }

        return {
            'Group Stockout Risk': {
                'data': result,
                'meta': {}
            }
        }