# src/inventory_analytics/infrastructure/persistence/excel/loader.py

import openpyxl
import warnings
from typing import Iterator, Optional
from .models import ExcelRow
from ....domain.models.transaction import Transaction, TransactionType
from ....domain.models.value_objects.money import Money
from ....domain.models.value_objects.quantity import Quantity
from ....domain.services.adjustment_rules import AdjustmentRules
from ....application.interfaces.progress_reporter import IProgressReporter
from ....infrastructure.calendar.date_parser import parse_date


class ExcelLoader:
    """Loads Excel inventory file, handles optional columns and 'flag' field."""
    REQUIRED_COLS = {'date', 'product code', 'product name', 'in', 'out'}
    NUMERIC_COLS = {'in', 'out', 'in price', 'out price', 'total in price', 'total out price'}

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.wb = None

    def load_raw_rows(self) -> Iterator[ExcelRow]:
        self.wb = openpyxl.load_workbook(self.file_path, read_only=True)
        ws = self.wb.active
        rows = iter(ws.iter_rows(values_only=True))
        header = next(rows, None)
        if not header:
            raise ValueError("Empty Excel file")

        # Build column map (header -> index), case-insensitive
        hdr = [str(c).strip().lower() if c else "" for c in header]
        col_map = {name: idx for idx, name in enumerate(hdr)}

        # Check required columns
        missing = [c for c in self.REQUIRED_COLS if c not in col_map]
        if missing:
            warnings.warn(f"Missing required columns: {missing}. Some values will default to 0/empty.")

        # Identify optional columns
        flag_col = col_map.get('flag')  # might be None
        desc_col = col_map.get('description')

        for row_idx, row in enumerate(rows, start=2):  # row_idx for error messages
            if not any(row):
                continue
            try:
                def get_val(col_name, default=0.0):
                    idx = col_map.get(col_name)
                    if idx is None:
                        if col_name in self.NUMERIC_COLS:
                            return default
                        return default if col_name not in {'flag', 'description'} else ""
                    val = row[idx]
                    if col_name in self.NUMERIC_COLS:
                        return float(val) if val is not None else default
                    return str(val) if val is not None else ""

                yield ExcelRow(
                    date=get_val('date', ''),
                    product_code=get_val('product code', ''),
                    product_name=get_val('product name', ''),
                    in_qty=get_val('in', 0.0),
                    out_qty=get_val('out', 0.0),
                    in_price=get_val('in price', 0.0),
                    out_price=get_val('out price', 0.0),
                    total_in_price=get_val('total in price', 0.0),
                    total_out_price=get_val('total out price', 0.0),
                    description=get_val('description', '') if desc_col is not None else '',
                    flag=get_val('flag', '') if flag_col is not None else ''
                )
            except Exception as e:
                raise ValueError(f"Error in row {row_idx}: {e}")

    def close(self):
        if self.wb:
            self.wb.close()

    def to_transactions(self, progress: Optional[IProgressReporter] = None) -> Iterator[Transaction]:
        raw_rows = list(self.load_raw_rows())
        if progress:
            progress.start(len(raw_rows), "Parsing transactions")
        for row in raw_rows:
            tx_type = AdjustmentRules.determine_tx_type(
                in_qty=row.in_qty, out_qty=row.out_qty,
                description=row.description, flag=row.flag
            )
            if tx_type == TransactionType.PURCHASE:
                qty = Quantity(row.in_qty)
                unit_price = Money(row.in_price)
                total_price = Money(row.total_in_price)
            elif tx_type == TransactionType.SALE:
                qty = Quantity(row.out_qty)
                unit_price = Money(row.out_price)
                total_price = Money(row.total_out_price)
            elif tx_type == TransactionType.ADJUSTMENT_IN:
                qty = Quantity(row.in_qty)
                unit_price = Money(row.in_price) if row.in_price else Money(0)
                total_price = Money(row.total_in_price) if row.total_in_price else Money(0)
            elif tx_type == TransactionType.ADJUSTMENT_OUT:
                qty = Quantity(row.out_qty)
                unit_price = Money(row.out_price) if row.out_price else Money(0)
                total_price = Money(row.total_out_price) if row.total_out_price else Money(0)
            else:
                raise ValueError(f"Unknown transaction type for row: {row}")

            tx = Transaction(
                date=parse_date(row.date),
                product_code=row.product_code,
                product_name=row.product_name,
                tx_type=tx_type,
                quantity=qty,
                unit_price=unit_price,
                total_price=total_price,
                description=row.flag or row.description  # preserve flag text in description
            )
            yield tx
            if progress:
                progress.update()
        if progress:
            progress.finish()