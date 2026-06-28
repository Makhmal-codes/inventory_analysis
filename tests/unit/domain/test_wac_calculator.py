# tests/unit/domain/test_wac_calculator.py
"""
Unit tests for the Weighted Average Cost calculator.
"""

import pytest
from decimal import Decimal
from inventory_analytics.domain.models.value_objects.money import Money
from inventory_analytics.domain.models.value_objects.quantity import Quantity
from inventory_analytics.domain.models.inventory_state import InventoryState
from inventory_analytics.domain.models.transaction import Transaction, TransactionType
from inventory_analytics.domain.services.wac_calculator import WACCalculator
from inventory_analytics.domain.models.value_objects.jalali_date import JalaliDate


def test_purchase_increases_inventory():
    state = InventoryState(product_code="A")
    wac = WACCalculator()
    tx = Transaction(
        date=JalaliDate(1404, 9, 1),
        product_code="A", product_name="A",
        tx_type=TransactionType.PURCHASE,
        quantity=Quantity(10), unit_price=Money(100), total_price=Money(1000)
    )
    cogs = wac.process_transaction(state, tx)
    assert cogs is None
    assert state.quantity.value == 10
    assert state.total_cost.amount == 1000
    assert state.average_cost.amount == 100


def test_sale_reduces_inventory_and_returns_cogs():
    state = InventoryState(product_code="B", quantity=Quantity(5), total_cost=Money(500))
    wac = WACCalculator()
    tx = Transaction(
        date=JalaliDate(1404, 9, 2),
        product_code="B", product_name="B",
        tx_type=TransactionType.SALE,
        quantity=Quantity(2), unit_price=Money(0), total_price=Money(200)
    )
    cogs = wac.process_transaction(state, tx)
    assert cogs is not None
    assert cogs.amount == 200  # 2 * 100
    assert state.quantity.value == 3
    assert state.total_cost.amount == 300


def test_multiple_purchases_wac():
    """Weighted average cost should update correctly with multiple purchases."""
    state = InventoryState(product_code="C")
    wac = WACCalculator()
    # Purchase 1: 5 units @ 10 = 50
    tx1 = Transaction(date=JalaliDate(1404, 9, 1), product_code="C", product_name="C",
                      tx_type=TransactionType.PURCHASE,
                      quantity=Quantity(5), unit_price=Money(10), total_price=Money(50))
    wac.process_transaction(state, tx1)
    # Purchase 2: 5 units @ 20 = 100
    tx2 = Transaction(date=JalaliDate(1404, 9, 2), product_code="C", product_name="C",
                      tx_type=TransactionType.PURCHASE,
                      quantity=Quantity(5), unit_price=Money(20), total_price=Money(100))
    wac.process_transaction(state, tx2)
    assert state.quantity.value == 10
    assert state.total_cost.amount == 150
    assert state.average_cost.amount == 15
    # Sale 2 units
    tx3 = Transaction(date=JalaliDate(1404, 9, 3), product_code="C", product_name="C",
                      tx_type=TransactionType.SALE,
                      quantity=Quantity(2), unit_price=Money(30), total_price=Money(60))
    cogs = wac.process_transaction(state, tx3)
    assert cogs.amount == 30  # 2 * 15
    assert state.quantity.value == 8
    assert state.total_cost.amount == 120