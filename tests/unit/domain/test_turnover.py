# tests/unit/domain/test_turnover.py
"""
Test the Inventory Turnover & DIO KPI calculations with known data.
"""

from decimal import Decimal
from inventory_analytics.domain.models.transaction import Transaction, TransactionType
from inventory_analytics.domain.models.value_objects.jalali_date import JalaliDate
from inventory_analytics.domain.models.value_objects.money import Money
from inventory_analytics.domain.models.value_objects.quantity import Quantity
from inventory_analytics.infrastructure.kpis.inventory_turnover import InventoryTurnoverDIO


def test_simple_product_turnover():
    # One purchase of 10 units at 1000 each = 10000, then sell 8, ending stock 2.
    txs = [
        Transaction(JalaliDate(1404, 10, 1), "P1", "Product 1", TransactionType.PURCHASE,
                    Quantity(10), Money(1000), Money(10000)),
        Transaction(JalaliDate(1404, 10, 5), "P1", "Product 1", TransactionType.SALE,
                    Quantity(8), Money(1200), Money(9600)),
    ]
    kpi = InventoryTurnoverDIO()
    result = kpi.calculate(txs, [])   # no product list needed for names, will use code
    data = result['Inventory Turnover & DIO']
    assert 'P1' in data
    p = data['P1']
    # COGS = 8 * 1000 = 8000, ending value = 2*1000=2000, avg inv = (0+2000)/2=1000
    # turnover = 8000/1000 = 8.0
    # product days = (10/5 - 10/1)+1 = 5 days
    # DIO = (1000/8000)*5 = 0.625 → 0.6 rounded
    assert p['turnover'] == 8.0
    assert round(p['days_outstanding'], 1) == 0.6
    # Period days = 5, first in date: 1404/10/01, first sell: 1404/10/05
    assert p['first_in_date'] == '1404/10/01'
    assert p['first_sell_date'] == '1404/10/05'
    assert p['period_days'] == 5