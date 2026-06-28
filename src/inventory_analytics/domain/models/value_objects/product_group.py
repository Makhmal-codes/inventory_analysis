# src/inventory_analytics/domain/models/value_objects/product_group.py
"""
Product group value object.
Extracted from the first 2 digits of the product code.
"""

from dataclasses import dataclass

@dataclass(frozen=True)
class ProductGroup:
    code: str
    name: str