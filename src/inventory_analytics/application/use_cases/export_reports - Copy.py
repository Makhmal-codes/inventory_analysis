# src/inventory_analytics/application/use_cases/export_reports.py
"""
Excel export engine – creates a beautifully formatted workbook.
- Dashboard sheet with summary metrics, bar chart, and two smoothed line charts
- Every KPI sheet gets: frozen header row, bold header with dark fill,
  alternating row colours for readability, data bars on numeric columns,
  thousand separators on money columns, and any special colour rules
  (ABC classes, risk levels, month highlights).
- Negative numbers are always highlighted with red background and dark red font.
"""

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import DataBarRule, ColorScaleRule
from typing import Dict, Any, List, Union, Tuple
from collections import defaultdict
from decimal import Decimal

from ...infrastructure.persistence.excel.progress import TqdmProgressReporter
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.calendar.jalali_adapter import get_persian_month_name
from ...infrastructure.config.settings import settings

# ----------------------------------------------------------------------
# Colour constants – all taken from config.toml for easy customisation
# ----------------------------------------------------------------------
HEADER_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")  # dark blue
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
ROW_FILL_EVEN = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")  # light blue
ROW_FILL_ODD  = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")  # white
RED_FILL      = PatternFill(start_color=settings.red_fill, end_color=settings.red_fill, fill_type="solid")
RED_FONT      = Font(color=settings.red_font)
GREEN_FILL    = PatternFill(start_color=settings.green_fill, end_color=settings.green_fill, fill_type="solid")
YELLOW_FILL   = PatternFill(start_color=settings.yellow_fill, end_color=settings.yellow_fill, fill_type="solid")
GREY_FILL     = PatternFill(start_color=settings.grey_fill, end_color=settings.grey_fill, fill_type="solid")
MONEY_FORMAT  = settings.thousand_separator_format

# ABC / Pareto class colours (used for individual cell backgrounds)
ABC_COLORS = {
    'A': settings.green_fill,
    'B': settings.yellow_fill,
    'C': settings.red_fill
}
RISK_COLORS = {
    'urgent': settings.red_fill,
    'reorder': settings.yellow_fill,
    'safe': settings.green_fill,
    'unknown': settings.grey_fill
}

# Money‑related column keywords
MONEY_KEYWORDS = {
    "gross profit", "avg_cost", "total_value", "total_in_price",
    "total_out_price", "in_price", "out_price", "unit_price",
    "cost", "profit", "price", "amount", "revenue", "turnover",
    "current_month_revenue", "previous_month_revenue", "change",
    "ending_stock_value", "cogs"
}


def _style_sheet(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    """
    Apply universal styling to a sheet:
    - Header row: bold white font on dark blue background, centred alignment
    - Alternating row colours for readability
    - Freeze top row if configured
    - Auto‑fit column widths
    - Thousand separators on money columns
    - Data bars on all numeric columns
    - Red highlight for rows with any negative number
    """
    max_row = ws.max_row
    max_col = ws.max_column
    if max_row < 1:
        return

    # ----- Header row styling -----
    for col in range(1, max_col + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center')

    # ----- Freeze top row -----
    if settings.freeze_top_row:
        ws.freeze_panes = 'A2'

    # ----- Column widths -----
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 60)  # slightly more padding

    # ----- Alternating row colours (starting from row 2) -----
    for row_idx in range(2, max_row + 1):
        row_fill = ROW_FILL_EVEN if row_idx % 2 == 0 else ROW_FILL_ODD
        for col_idx in range(1, max_col + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            # Only apply if no special fill already exists (e.g. risk colours)
            if cell.fill == PatternFill():  # default fill
                cell.fill = row_fill

    # ----- Money format on recognised columns -----
    if max_row > 1:
        headers = [ws.cell(row=1, column=col).value for col in range(1, max_col + 1)]
        for col_idx, header in enumerate(headers, 1):
            if header and any(kw in str(header).lower() for kw in MONEY_KEYWORDS):
                col_letter = get_column_letter(col_idx)
                for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx, max_row=max_row):
                    for c in row:
                        if isinstance(c.value, (int, float)):
                            c.number_format = MONEY_FORMAT

    # ----- Data bars on numeric columns (all but header) -----
    for col_idx, header in enumerate(headers, 1):
        if header is None:
            continue
        col_letter = get_column_letter(col_idx)
        # Apply data bars to any column that might contain numbers (we check a few cells)
        # We'll apply to columns whose header is not purely categorical
        # A simple heuristic: if column name contains a money keyword or typical numeric label
        col_name = str(header).lower()
        if any(kw in col_name for kw in MONEY_KEYWORDS.union({
            'quantity', 'turnover', 'days_outstanding', 'days_coverage',
            'stocks_available', 'gross_margin_%', 'change_%', 'ending_stock',
            'cumulative_%', 'revenue_share_%', 'percent_of_total', 'rank',
            'total_stock', '0-30 days', '31-60 days', '61-90 days',
            '91-120 days', '121-180 days', '180+ days', 'urgent_count',
            'reorder_count', 'safe_count', 'total_stock_qty'
        })):
            ws.conditional_formatting.add(
                f"{col_letter}2:{col_letter}{max_row}",
                DataBarRule(start_type='min', end_type='max', color=settings.data_bar_color, showValue=True)
            )

    # ----- Red rows for any row containing a negative number -----
    for row in ws.iter_rows(min_row=2, max_row=max_row):
        has_negative = any(
            isinstance(cell.value, (int, float)) and cell.value < 0
            for cell in row
        )
        if has_negative:
            for cell in row:
                cell.fill = RED_FILL
                cell.font = RED_FONT


def export_to_excel(
    kpi_results: Dict[str, Any],
    transactions: List[Transaction],
    output_path: str,
    show_progress: bool = True
) -> None:
    """
    Main entry point: writes all KPI results to a professionally styled Excel workbook.
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    progress = TqdmProgressReporter() if show_progress else None
    total_items = sum(
        len(v) if isinstance(v, dict) else (len(v) if isinstance(v, list) else 1)
        for v in kpi_results.values()
    )
    if progress:
        progress.start(total_items, "Writing Excel sheets")

    # ----- Write all KPI sheets --------------------------------------------
    for sheet_name, data in kpi_results.items():
        ws = wb.create_sheet(title=sheet_name[:31])

        # ----- Write the table ---------------------------------------------
        if isinstance(data, dict) and data:
            sample = next(iter(data.values()))
            if isinstance(sample, dict):
                is_product_kpi = 'product_code' in sample
                if is_product_kpi:
                    headers = ['Product Code'] + list(sample.keys())
                    ws.append(headers)
                    for key, vals in data.items():
                        row_data = [key] + [vals.get(k, '') for k in headers[1:]]
                        ws.append(row_data)
                else:
                    headers = list(sample.keys())
                    ws.append(headers)
                    for key, vals in data.items():
                        row_data = [vals.get(k, '') for k in headers]
                        ws.append(row_data)
                if progress:
                    progress.update(len(data))
            else:
                ws.append(['Key', 'Value'])
                for k, v in data.items():
                    ws.append([k, v])
                if progress:
                    progress.update(1)
        elif isinstance(data, list) and data:
            if len(data) > 0 and isinstance(data[0], dict):
                headers = list(data[0].keys())
                ws.append(headers)
                for item in data:
                    ws.append([item.get(k, '') for k in headers])
                if progress:
                    progress.update(len(data))
            else:
                ws.append(['Value'])
                for item in data:
                    ws.append([item])
                if progress:
                    progress.update(len(data))
        else:
            ws.append([str(data)])
            if progress:
                progress.update(1)

        # ----- Apply universal styling (headers, alternating rows, data bars, etc.) -----
        _style_sheet(ws)

        # ----- Special sheet‑specific colour rules ------------------------

        # Monthly Top Sellers: highlight first row of each month in yellow
        if sheet_name == 'Monthly Top Sellers':
            month_col_idx = None
            for col_idx, header_cell in enumerate(ws[1], 1):
                if header_cell.value and 'month' == str(header_cell.value).lower():
                    month_col_idx = col_idx
                    break
            if month_col_idx:
                month_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
                month_font = Font(bold=True)
                previous_month = None
                for row_idx in range(2, ws.max_row + 1):
                    current_month = ws.cell(row=row_idx, column=month_col_idx).value
                    if current_month != previous_month:
                        for col in range(1, ws.max_column + 1):
                            cell = ws.cell(row=row_idx, column=col)
                            cell.fill = month_fill
                            cell.font = month_font
                        previous_month = current_month

        # Gross Margin % : colour scale on margin column
        if sheet_name == 'Gross Margin %':
            for col_idx, header_cell in enumerate(ws[1], 1):
                if header_cell.value and 'gross_margin_%' in str(header_cell.value).lower():
                    col_letter = get_column_letter(col_idx)
                    ws.conditional_formatting.add(
                        f"{col_letter}2:{col_letter}{ws.max_row}",
                        ColorScaleRule(start_type='min', start_color='FF0000',
                                       mid_type='percentile', mid_value=50, mid_color='FFFF00',
                                       end_type='max', end_color='00FF00')
                    )

        # ABC Analysis & Gross Profit Pareto: colour class column
        if sheet_name in ('ABC Analysis', 'Gross Profit Pareto'):
            class_col_name = 'abc_class' if sheet_name == 'ABC Analysis' else 'pareto_class'
            for col_idx, header_cell in enumerate(ws[1], 1):
                if header_cell.value and class_col_name in str(header_cell.value).lower():
                    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
                        for cell in row:
                            if cell.value in ABC_COLORS:
                                cell.fill = PatternFill(start_color=ABC_COLORS[cell.value],
                                                       end_color=ABC_COLORS[cell.value],
                                                       fill_type="solid")

        # Monthly Trend: green/red on change_% column
        if sheet_name == 'Monthly Trend':
            for col_idx, header_cell in enumerate(ws[1], 1):
                if header_cell.value and 'change_%' in str(header_cell.value).lower():
                    green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
                    red_fill_trend = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
                    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
                        for cell in row:
                            if isinstance(cell.value, (int, float)):
                                if cell.value > 0:
                                    cell.fill = green_fill
                                elif cell.value < 0:
                                    cell.fill = red_fill_trend

        # Stockout Risk & Group Stockout Risk: colour rows by risk level
        if sheet_name in ('Stockout Risk', 'Group Stockout Risk'):
            risk_col_idx = None
            for col_idx, header_cell in enumerate(ws[1], 1):
                if header_cell.value and ('stockout_risk' in str(header_cell.value).lower() or 'urgent_count' in str(header_cell.value).lower()):
                    risk_col_idx = col_idx
                    break
            if risk_col_idx and 'stockout_risk' in str(ws.cell(row=1, column=risk_col_idx).value).lower():
                for row_idx in range(2, ws.max_row + 1):
                    risk_value = ws.cell(row=row_idx, column=risk_col_idx).value
                    if risk_value in RISK_COLORS:
                        fill_color = RISK_COLORS[risk_value]
                        for col in range(1, ws.max_column + 1):
                            ws.cell(row=row_idx, column=col).fill = PatternFill(
                                start_color=fill_color, end_color=fill_color, fill_type="solid"
                            )

    # ===================== DASHBOARD SHEET =================================
    dash = wb.create_sheet("Dashboard", 0)

    # ---- Summary metrics -------------------------------------------------
    total_revenue = sum(tx.total_price.amount for tx in transactions if tx.tx_type == TransactionType.SALE)
    total_profit = Decimal(0)
    gpwac_data = kpi_results.get('Gross Profit by WAC', {})
    if isinstance(gpwac_data, dict):
        for vals in gpwac_data.values():
            if isinstance(vals, dict) and 'gross_profit' in vals:
                total_profit += Decimal(str(vals['gross_profit']))
    unique_products = len({tx.product_code for tx in transactions})
    total_transactions = len(transactions)

    dash.append(["Summary Metrics"])
    dash.append(["Total Gross Profit", float(total_profit)])
    dash.append(["Total Revenue", float(total_revenue)])
    dash.append(["Number of Products", unique_products])
    dash.append(["Total Transactions", total_transactions])

    # ---- Data for charts -------------------------------------------------
    sorted_txs = sorted(transactions, key=lambda tx: (tx.date.year, tx.date.month, tx.date.day))
    monthly_revenue = defaultdict(Decimal)
    for tx in sorted_txs:
        if tx.tx_type == TransactionType.SALE:
            month_key = (tx.date.year, tx.date.month)
            monthly_revenue[month_key] += tx.total_price.amount

    wac = WACCalculator()
    inventory_state = {}
    monthly_inventory_value = {}
    for tx in sorted_txs:
        code = tx.product_code
        if code not in inventory_state:
            inventory_state[code] = InventoryState(product_code=code)
        wac.process_transaction(inventory_state[code], tx)
        month_key = (tx.date.year, tx.date.month)
        monthly_inventory_value[month_key] = sum(s.total_cost.amount for s in inventory_state.values())

    monthly_profit_data = kpi_results.get('Monthly Gross Profit', {})
    monthly_profit_dict = {}
    if isinstance(monthly_profit_data, dict):
        for row in monthly_profit_data.values():
            if isinstance(row, dict):
                year = row.get('year')
                month = row.get('month')
                profit = row.get('gross_profit', 0)
                if year is not None and month is not None:
                    monthly_profit_dict[(year, month)] = profit

    def write_chart_data(sheet, start_row, title, data_dict, value_label) -> Tuple[int, int]:
        """Writes a title, headers, and data rows; returns (first_data_row, last_data_row)."""
        sheet.cell(row=start_row, column=1, value=title).font = Font(bold=True, size=12)
        headers_row = start_row + 1
        sheet.cell(row=headers_row, column=1, value="Month")
        sheet.cell(row=headers_row, column=2, value=value_label)
        data_row = headers_row + 1
        for (year, month), value in sorted(data_dict.items()):
            month_name = get_persian_month_name(month)
            sheet.cell(row=data_row, column=1, value=f"{year} {month_name}")
            sheet.cell(row=data_row, column=2, value=float(value))
            data_row += 1
        return (headers_row + 1, data_row - 1)

    dash.append([])
    profit_first, profit_last = write_chart_data(dash, dash.max_row + 1, "Monthly Gross Profit", monthly_profit_dict, "Profit")
    start_rev_row = dash.max_row + 2
    rev_first, rev_last = write_chart_data(dash, start_rev_row, "Monthly Sales Revenue", monthly_revenue, "Revenue")
    start_inv_row = dash.max_row + 2
    inv_first, inv_last = write_chart_data(dash, start_inv_row, "Monthly Inventory Value", monthly_inventory_value, "Inventory Value")

    # ---- Chart 1: Gross Profit bar chart ---------------------------------
    profit_chart = BarChart()
    profit_chart.type = "col"
    profit_chart.title = "Monthly Gross Profit"
    profit_chart.y_axis.title = "Profit (IRR)"
    profit_chart.x_axis.title = "Month"
    profit_chart.width = 20
    profit_chart.height = 12
    profit_data_ref = Reference(dash, min_col=2, min_row=profit_first - 1, max_row=profit_last)
    profit_cats_ref = Reference(dash, min_col=1, min_row=profit_first, max_row=profit_last)
    profit_chart.add_data(profit_data_ref, titles_from_data=True)
    profit_chart.set_categories(profit_cats_ref)
    dash.add_chart(profit_chart, "D5")

    # ---- Chart 2: Revenue smoothed line chart ----------------------------
    rev_chart = LineChart()
    rev_chart.title = "Monthly Sales Revenue"
    rev_chart.y_axis.title = "Revenue (IRR)"
    rev_chart.x_axis.title = "Month"
    rev_chart.width = 20
    rev_chart.height = 12
    rev_chart.smooth = True
    rev_data_ref = Reference(dash, min_col=2, min_row=rev_first - 1, max_row=rev_last)
    rev_cats_ref = Reference(dash, min_col=1, min_row=rev_first, max_row=rev_last)
    rev_chart.add_data(rev_data_ref, titles_from_data=True)
    rev_chart.set_categories(rev_cats_ref)
    dash.add_chart(rev_chart, "D20")

    # ---- Chart 3: Inventory Value smoothed line chart --------------------
    inv_chart = LineChart()
    inv_chart.title = "Monthly Inventory Value"
    inv_chart.y_axis.title = "Value (IRR)"
    inv_chart.x_axis.title = "Month"
    inv_chart.width = 20
    inv_chart.height = 12
    inv_chart.smooth = True
    inv_data_ref = Reference(dash, min_col=2, min_row=inv_first - 1, max_row=inv_last)
    inv_cats_ref = Reference(dash, min_col=1, min_row=inv_first, max_row=inv_last)
    inv_chart.add_data(inv_data_ref, titles_from_data=True)
    inv_chart.set_categories(inv_cats_ref)
    dash.add_chart(inv_chart, "D35")

    # ---- Style the dashboard sheet as well -------------------------------
    # Bold headers in the summary area
    for row in dash.iter_rows(min_row=1, max_row=1):
        for cell in row:
            cell.font = Font(bold=True, size=11)
    # Money format for all numeric cells
    for row in dash.iter_rows(min_row=2, max_row=dash.max_row):
        for cell in row:
            if isinstance(cell.value, (int, float)):
                cell.number_format = MONEY_FORMAT
    # Freeze top row
    dash.freeze_panes = 'A2'

    # ---- Save workbook ---------------------------------------------------
    wb.save(output_path)
    if progress:
        progress.finish()