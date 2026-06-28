# tests/unit/domain/test_adjustment_rules.py
"""
Tests for the simplified adjustment rules.
With no description/flag information, every in>0 row is a PURCHASE
and every out>0 row is a SALE.
"""

from inventory_analytics.domain.services.adjustment_rules import AdjustmentRules
from inventory_analytics.domain.models.transaction import TransactionType


def test_purchase():
    """Standard purchase row."""
    assert AdjustmentRules.determine_tx_type(10, 0) == TransactionType.PURCHASE


def test_sale():
    """Standard sale row."""
    assert AdjustmentRules.determine_tx_type(0, 5) == TransactionType.SALE


def test_row_with_description_is_ignored():
    """The description field is no longer used – it's still a purchase."""
    assert AdjustmentRules.determine_tx_type(3, 0, description="adjustment") == TransactionType.PURCHASE


def test_row_with_flag_is_ignored():
    """The flag field is no longer used – it's still a sale."""
    assert AdjustmentRules.determine_tx_type(0, 2, flag="تعدیل") == TransactionType.SALE


def test_opening_flag():
    """Opening flag is also ignored – it's a purchase because in>0."""
    # Previous code treated 'opening' specially; now it's just a purchase.
    assert AdjustmentRules.determine_tx_type(100, 0, flag="opening") == TransactionType.PURCHASE