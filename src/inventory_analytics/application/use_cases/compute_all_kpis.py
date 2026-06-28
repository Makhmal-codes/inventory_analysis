from typing import List, Dict, Any
from ...domain.models.transaction import Transaction
from ...domain.models.product import Product
from ...infrastructure.kpis.kpi_registry import KPIRegistry

def compute_all_kpis(transactions: List[Transaction]) -> Dict[str, Any]:
    # Extract unique products from transactions
    products = {tx.product_code: Product(tx.product_code, tx.product_name) for tx in transactions}.values()
    registry = KPIRegistry()
    registry.discover_and_load()
    results = {}
    for kpi_calc in registry.get_all_kpis():
        kpi_results = kpi_calc.calculate(transactions, list(products))
        results.update(kpi_results)  # merge dictionaries
    return results