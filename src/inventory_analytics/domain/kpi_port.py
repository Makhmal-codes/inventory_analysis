# src/inventory_analytics/domain/kpi_port.py
"""
Abstract base class for all KPI calculators.

Every calculate() method must return a dictionary where:
- Keys are sheet names.
- Each value is a dict with:
    'data' : the actual table data (dict of rows, list of dicts, or plain value)
    'meta' : (optional) formatting instructions for the exporter
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from ..domain.models.transaction import Transaction
from ..domain.models.product import Product


class IKPICalculator(ABC):
    @abstractmethod
    def calculate(
        self,
        transactions: List[Transaction],
        products: List[Product],
        states: dict = None
    ) -> Dict[str, Any]:
        """
        Returns a dict mapping sheet_name -> {
            'data': ...,
            'meta': { ... }   # optional
        }
        """
        ...