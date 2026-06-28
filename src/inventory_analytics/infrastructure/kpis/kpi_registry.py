import importlib
import pkgutil
from ...domain.kpi_port import IKPICalculator

class KPIRegistry:
    def __init__(self):
        self._kpis: list[IKPICalculator] = []

    def discover_and_load(self, package_path: str = 'inventory_analytics.infrastructure.kpis'):
        package = importlib.import_module(package_path)
        for importer, modname, ispkg in pkgutil.iter_modules(package.__path__):
            if modname.startswith('_') or ispkg:
                continue
            module = importlib.import_module(f"{package_path}.{modname}")
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if isinstance(attr, type) and issubclass(attr, IKPICalculator) and attr is not IKPICalculator:
                    self._kpis.append(attr())

    def get_all_kpis(self) -> list[IKPICalculator]:
        return self._kpis