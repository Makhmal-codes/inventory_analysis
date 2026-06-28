# src/inventory_analytics/infrastructure/kpis/group_turnover.py
"""
Group-level turnover and DIO.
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
from ...domain.models.value_objects.jalali_date import JalaliDate

class GroupTurnoverDIO(IKPICalculator):
    def calculate(self, transactions, products, states=None):
        sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
        if not sorted_txs:
            return {'Group Turnover & DIO': {}}
        first_date = sorted_txs[0].date
        last_date = sorted_txs[-1].date
        j_first = first_date.to_jdatetime()
        j_last = last_date.to_jdatetime()
        total_days = (j_last - j_first).days + 1

        grouper = ProductGrouper()
        wac = WACCalculator()
        inventory = {}
        cogs_acc = defaultdict(Decimal)
        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
                cogs_acc[code] = Decimal(0)
            state = inventory[code]
            cogs = wac.process_transaction(state, tx)
            if cogs is not None and tx.tx_type == TransactionType.SALE:
                cogs_acc[code] += cogs.amount

        group_cogs = defaultdict(Decimal)
        group_ending = defaultdict(Decimal)
        for code, state in inventory.items():
            group = grouper.get_group(code)
            group_cogs[group.name] += cogs_acc[code]
            group_ending[group.name] += state.total_cost.amount

        result = {}
        total_cogs = Decimal(0)
        total_ending = Decimal(0)
        for idx, (group_name, cogs) in enumerate(sorted(group_cogs.items()), start=1):
            end_val = group_ending[group_name]
            avg_inv = end_val / Decimal(2)   # beginning zero assumption
            turnover = float(cogs / avg_inv) if avg_inv != 0 else 0.0
            dio = float((avg_inv / cogs) * Decimal(total_days)) if cogs != 0 else 0.0
            result[f"G{idx:03d}"] = {
                'group_name': group_name,
                'cogs': float(cogs),
                'ending_stock_value': float(end_val),
                'turnover': round(turnover, 2),
                'days_outstanding': round(dio, 1)
            }
            total_cogs += cogs
            total_ending += end_val

        overall_avg = total_ending / Decimal(2)
        overall_turnover = float(total_cogs / overall_avg) if overall_avg != 0 else 0.0
        overall_dio = float((overall_avg / total_cogs) * Decimal(total_days)) if total_cogs != 0 else 0.0
        result['**TOTAL**'] = {
            'group_name': 'کل',
            'cogs': float(total_cogs),
            'ending_stock_value': float(total_ending),
            'turnover': round(overall_turnover, 2),
            'days_outstanding': round(overall_dio, 1)
        }
        return {
            'Group Turnover & DIO': {
                'data': result,
                'meta': {
                    'money_columns': ['cogs', 'ending_stock_value', 'turnover']
                }
            }
        }