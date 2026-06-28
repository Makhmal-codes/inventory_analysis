from dataclasses import dataclass
from typing import Dict, Any

@dataclass
class KPIResult:
    kpi_name: str
    result: Dict[str, Any]  # flexible structure