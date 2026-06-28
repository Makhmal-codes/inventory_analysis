# tests/unit/domain/test_inventory_state.py
"""
Tests for InventoryState aggregate root.
"""

from decimal import Decimal
from inventory_analytics.domain.models.inventory_state import InventoryState
from inventory_analytics.domain.models.value_objects.money import Money
from inventory_analytics.domain.models.value_objects.quantity import Quantity


def test_average_cost_zero_when_no_stock():
    state = InventoryState(product_code="X")
    assert state.average_cost.amount == 0


def test_apply_adjustment_in_zero_cost():
    state = InventoryState(product_code="X")
    state.apply_adjustment(Quantity(5), zero_cost=True)
    assert state.quantity.value == 5
    assert state.total_cost.amount == 0


def test_apply_adjustment_out_reduces_value():
    state = InventoryState(product_code="X", quantity=Quantity(10), total_cost=Money(100))
    state.apply_adjustment(Quantity(-3), zero_cost=False)
    assert state.quantity.value == 7
    assert state.total_cost.amount == 70  # 10 per unit, removed 3*10