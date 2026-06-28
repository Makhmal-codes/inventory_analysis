# src/inventory_analytics/infrastructure/persistence/excel/group_loader.py
"""
Loads product group friendly names from an Excel file.
Expected columns: group_code, group_name
Gracefully handles missing file, missing columns, and empty cells.
"""

import openpyxl
from pathlib import Path
from typing import Dict
import warnings


def load_group_mapping(file_path: str) -> Dict[str, str]:
    """
    Return a mapping of group_code (string) -> group_name (string).
    If the file is missing or invalid, returns an empty dict and issues a warning.
    """
    path = Path(file_path)
    if not path.exists():
        warnings.warn(f"Group mapping file not found: {file_path}. Product groups will use codes.")
        return {}

    mapping = {}
    try:
        wb = openpyxl.load_workbook(file_path, read_only=True)
        ws = wb.active
        rows = iter(ws.iter_rows(values_only=True))
        header = next(rows, None)
        if not header:
            wb.close()
            warnings.warn("Group mapping file is empty.")
            return mapping

        hdr = [str(c).strip().lower() if c else "" for c in header]
        code_idx = hdr.index('group_code') if 'group_code' in hdr else None
        name_idx = hdr.index('group_name') if 'group_name' in hdr else None

        if code_idx is None or name_idx is None:
            wb.close()
            warnings.warn("Missing 'group_code' or 'group_name' column in group mapping file.")
            return mapping

        for row in rows:
            if not any(row):
                continue
            code = str(row[code_idx]).strip() if row[code_idx] is not None else ""
            name = str(row[name_idx]).strip() if row[name_idx] is not None else ""
            # Skip rows with empty code or name
            if not code or not name:
                continue
            mapping[code] = name
        wb.close()
    except Exception as e:
        warnings.warn(f"Error reading group mapping file: {e}. Product groups will use codes.")
        return {}

    return mapping