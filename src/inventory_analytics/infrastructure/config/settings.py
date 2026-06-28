# src/inventory_analytics/infrastructure/config/settings.py
"""
Application settings – loaded from config.toml (falling back to sensible defaults).
All KPI thresholds and formatting preferences are defined in the TOML file.
"""

import sys
from pathlib import Path
from typing import Dict, List, Any

# Python 3.11+ has tomllib in stdlib; older versions use tomli
if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None


class Settings:
    """Singleton-like settings container, loaded once from config.toml."""

    def __init__(self):
        # Default values (used if config.toml is missing or incomplete)
        self.app_name = "Inventory Analytics"
        self.adjustment_cost_policy = "zero"      # "zero" or "current"
        self.beginning_stock_is_zero = True
        self.currency = "IRR"
        self.thousand_separator_format = "#,##0"
        self.product_group_mapping_file = "product_groups.xlsx"
        
        # Colors
        self.red_fill = "FFC7CE"
        self.red_font = "9C0006"
        self.green_fill = "C6EFCE"
        self.yellow_fill = "FFEB9C"
        self.grey_fill = "D9D9D9"
        self.data_bar_color = "638EC6"

        # ABC / Pareto thresholds
        self.abc_class_a_threshold = 80
        self.abc_class_b_threshold = 95

        # Aging buckets
        self.aging_buckets = [
            {"name": "0-30 days",   "max_days": 30},
            {"name": "31-60 days",  "max_days": 60},
            {"name": "61-90 days",  "max_days": 90},
            {"name": "91-120 days", "max_days": 120},
            {"name": "121-180 days","max_days": 180},
            {"name": "180+ days",   "max_days": 999999},
        ]

        # Stockout risk thresholds
        self.stockout_urgent_threshold = 3
        self.stockout_reorder_threshold = 14

        # Monthly Top Sellers count
        self.monthly_top_sellers_count = 30

        # Excel freeze option
        self.freeze_top_row = True

        # Attempt to load from config.toml
        self._load_from_file()

    def _load_from_file(self):
        """Load settings from config.toml if it exists and merge with defaults."""
        config_path = Path(__file__).parent.parent.parent.parent.parent / "config.toml"
        if not config_path.exists():
            return

        if tomllib is None:
            # tomli not installed, cannot load TOML – keep defaults
            return

        with open(config_path, "rb") as f:
            data = tomllib.load(f)

        # General section
        general = data.get("general", {})
        self.app_name = general.get("app_name", self.app_name)
        self.adjustment_cost_policy = general.get("adjustment_cost_policy", self.adjustment_cost_policy)
        self.beginning_stock_is_zero = general.get("beginning_stock_is_zero", self.beginning_stock_is_zero)
        self.currency = general.get("currency", self.currency)
        self.thousand_separator_format = general.get("thousand_separator_format", self.thousand_separator_format)
        self.product_group_mapping_file = general.get("product_group_mapping_file", self.product_group_mapping_file)

        # Colors
        self.red_fill = general.get("red_fill", self.red_fill)
        self.red_font = general.get("red_font", self.red_font)
        self.green_fill = general.get("green_fill", self.green_fill)
        self.yellow_fill = general.get("yellow_fill", self.yellow_fill)
        self.grey_fill = general.get("grey_fill", self.grey_fill)
        self.data_bar_color = general.get("data_bar_color", self.data_bar_color)

        # ABC thresholds
        self.abc_class_a_threshold = general.get("abc_class_a_threshold", self.abc_class_a_threshold)
        self.abc_class_b_threshold = general.get("abc_class_b_threshold", self.abc_class_b_threshold)

        # Aging buckets
        if "aging_buckets" in general:
            self.aging_buckets = general["aging_buckets"]

        # Stockout risk thresholds
        self.stockout_urgent_threshold = general.get("stockout_urgent_threshold", self.stockout_urgent_threshold)
        self.stockout_reorder_threshold = general.get("stockout_reorder_threshold", self.stockout_reorder_threshold)

        # Monthly Top Sellers count
        self.monthly_top_sellers_count = general.get("monthly_top_sellers_count", self.monthly_top_sellers_count)

        # Freeze top row
        self.freeze_top_row = general.get("freeze_top_row", self.freeze_top_row)


# Convenience: create a global instance (can be overridden for tests)
settings = Settings()