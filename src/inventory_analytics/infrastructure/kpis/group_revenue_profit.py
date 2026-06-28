# src/inventory_analytics/infrastructure/kpis/group_revenue_profit.py
"""
Group-level revenue, gross profit, and margin summary.
"""

from typing import List, Dict, Any
from collections import defaultdict
from decimal import Decimal
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.utils.product_grouper import ProductGrouper

class GroupRevenueProfit(IKPICalculator):
    def calculate(self, transactions, products, states=None):
        grouper = ProductGrouper()
        # compute per-product gross profit first (WAC)
        wac = WACCalculator()
        inventory = {}
        profit_acc = defaultdict(Decimal)
        revenue_acc = defaultdict(Decimal)
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                profit_acc[code] = Decimal(0)
                revenue_acc[code] = Decimal(0)
            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if tx.tx_type == TransactionType.SALE:
                revenue_acc[code] += tx.total_price.amount
                if cogs is not None:
                    profit_acc[code] += (tx.total_price.amount - cogs.amount)

        # aggregate by group
        group_revenue = defaultdict(Decimal)
        group_profit = defaultdict(Decimal)
        group_ending_val = defaultdict(Decimal)
        for code, state in inventory.items():
            group = grouper.get_group(code)
            group_revenue[group.name] += revenue_acc[code]
            group_profit[group.name] += profit_acc[code]
            group_ending_val[group.name] += state.total_cost.amount

        # build result
        result = {}
        total_rev = Decimal(0)
        total_prof = Decimal(0)
        total_val = Decimal(0)
        for idx, (group_name, rev) in enumerate(sorted(group_revenue.items()), start=1):
            prof = group_profit[group_name]
            margin = (prof / rev * 100) if rev != 0 else 0.0
            end_val = group_ending_val[group_name]
            result[f"G{idx:03d}"] = {
                'group_name': group_name,
                'revenue': float(rev),
                'gross_profit': float(prof),
                'margin_%': round(float(margin), 1),
                'ending_stock_value': float(end_val)
            }
            total_rev += rev
            total_prof += prof
            total_val += end_val
        # TOTAL row
        total_margin = (total_prof / total_rev * 100) if total_rev != 0 else 0.0
        result['**TOTAL**'] = {
            'group_name': 'کل',
            'revenue': float(total_rev),
            'gross_profit': float(total_prof),
            'margin_%': round(float(total_margin), 1),
            'ending_stock_value': float(total_val)
        }
        return {
            'Group Revenue & Profit': {
                'data': result,
                'meta': {
                    'money_columns': ['revenue', 'gross_profit', 'ending_stock_value']
                }
            }
        }