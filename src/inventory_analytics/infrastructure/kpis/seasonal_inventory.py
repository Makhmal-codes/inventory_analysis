# src/inventory_analytics/infrastructure/kpis/seasonal_inventory.py

from typing import List, Dict, Any
from collections import defaultdict
from ...domain.kpi_port import IKPICalculator
from ...domain.models.transaction import Transaction
from ...domain.models.product import Product
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.calendar.jalali_adapter import get_season

# define season order for sorting (Spring = 1, Summer = 2, Autumn = 3, Winter = 4)
SEASON_ORDER = {"بهار": 1, "تابستان": 2, "پاییز": 3, "زمستان": 4}


class SeasonalInventoryValuation(IKPICalculator):
    def calculate(self,
                  transactions: List[Transaction],
                  products: List[Product],
                  states: dict = None) -> Dict[str, Any]:
        wac = WACCalculator()
        inventory = {}
        sorted_txs = sorted(transactions,
                            key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))

        # Track the latest snapshot of each product at the end of each season
        # season_snapshots[year_season][product_code] = InventoryState (copy)
        season_snapshots = defaultdict(dict)

        for tx in sorted_txs:
            code = tx.product_code
            if code not in inventory:
                inventory[code] = InventoryState(product_code=code)
            state = inventory[code]
            wac.process_transaction(state, tx)

            # Determine season for this transaction's date
            season = get_season(tx.date.month)
            year_season = f"{tx.date.year} {season}"

            # Save a snapshot of the current state for this product for the season
            # (overwrites previous snapshot of the same season with the latest transaction)
            season_snapshots[year_season][code] = InventoryState(
                product_code=code,
                quantity=state.quantity,
                total_cost=state.total_cost
            )

        # Build a list of rows sorted by product code, then season order, then year
        rows = []
        for year_season, prod_dict in season_snapshots.items():
            year_str, season_name = year_season.split(maxsplit=1)
            year = int(year_str)
            for code, state in prod_dict.items():
                product_name = next((p.name for p in products if p.code == code), code)
                rows.append({
                    'product_code': code,
                    'product_name': product_name,
                    'year_season': year_season,
                    'season': season_name,
                    'year': year,
                    'quantity': float(state.quantity.value),
                    'total_value': float(state.total_cost.amount)
                })

        # Sort rows by product_code, then season order, then year
        def sort_key(row):
            season_rank = SEASON_ORDER.get(row['season'], 0)
            return (row['product_code'], row['year'], season_rank)

        rows.sort(key=sort_key)

        # Reorder columns for Excel (exclude internal sorting columns)
        result_list = []
        for row in rows:
            result_list.append({
                'product_code': row['product_code'],
                'product_name': row['product_name'],
                'season': row['year_season'],
                'quantity': row['quantity'],
                'total_value': row['total_value']
            })

        return {
            'Seasonal Inventory Valuation': {
                'data': result_list,
                'meta': {
                    'money_columns': ['total_value']
                }
            }
        }