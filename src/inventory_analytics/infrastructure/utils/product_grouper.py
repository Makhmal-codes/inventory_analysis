# src/inventory_analytics/infrastructure/utils/product_grouper.py
"""
Utility to assign product groups based on product code prefix.
Reads friendly names from the group mapping Excel file.
If the file is missing or a code isn't mapped, falls back to "گروه XX".
"""

from pathlib import Path
from ...infrastructure.persistence.excel.group_loader import load_group_mapping
from ...infrastructure.config.settings import settings
from ...domain.models.value_objects.product_group import ProductGroup


class ProductGrouper:
    """Provides group information for products."""

    def __init__(self):
        self._mapping = None

    def _load(self):
        if self._mapping is None:
            group_file = settings.product_group_mapping_file
            # resolve relative to project root (where config.toml is)
            config_dir = Path(__file__).parent.parent.parent.parent.parent  # up to project root
            full_path = config_dir / group_file
            self._mapping = load_group_mapping(str(full_path))
            if not self._mapping:
                # Empty mapping => all products will get fallback group names
                self._mapping = {}

    def get_group(self, product_code: str) -> ProductGroup:
        self._load()
        code_prefix = product_code[:2]
        group_name = self._mapping.get(code_prefix, f"گروه {code_prefix}")
        return ProductGroup(code=code_prefix, name=group_name)