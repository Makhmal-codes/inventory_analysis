# tests/conftest.py
"""
Shared test fixtures for inventory analytics tests.
"""

import pytest
from decimal import Decimal
from inventory_analytics.domain.models.transaction import Transaction, TransactionType
from inventory_analytics.domain.models.value_objects.jalali_date import JalaliDate
from inventory_analytics.domain.models.value_objects.money import Money
from inventory_analytics.domain.models.value_objects.quantity import Quantity


@pytest.fixture
def sample_purchase():
    """A simple purchase transaction."""
    return Transaction(
        date=JalaliDate(1404, 10, 1),
        product_code="P001",
        product_name="Test Product",
        tx_type=TransactionType.PURCHASE,
        quantity=Quantity(10),
        unit_price=Money(100),
        total_price=Money(1000),
    )


@pytest.fixture
def sample_sale():
    """A simple sale transaction."""
    return Transaction(
        date=JalaliDate(1404, 10, 5),
        product_code="P001",
        product_name="Test Product",
        tx_type=TransactionType.SALE,
        quantity=Quantity(2),
        unit_price=Money(150),
        total_price=Money(300),
    )