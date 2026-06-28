# src/inventory_analytics/domain/models/product.py
"""
Product entity, including product group information.
"""

from dataclasses import dataclass
from .value_objects.product_group import ProductGroup

@dataclass
class Product:
    code: str
    name: str
    group: ProductGroup | None = None