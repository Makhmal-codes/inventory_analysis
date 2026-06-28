# src/inventory_analytics/infrastructure/persistence/excel/models.py

from dataclasses import dataclass

@dataclass
class ExcelRow:
    date: str
    product_code: str
    product_name: str
    in_qty: float
    out_qty: float
    in_price: float
    out_price: float
    total_in_price: float
    total_out_price: float
    description: str = ""
    flag: str = ""           # new