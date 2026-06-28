# src/inventory_analytics/application/use_cases/export_reports.py
"""
Generic Excel export engine with per‑sheet styling via 'meta'.
Writes all KPI results, applies universal styling (headers, alternating rows,
data bars, money format), then applies per‑sheet special formatting rules
that each KPI defines in its 'meta' section.
"""

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import DataBarRule, ColorScaleRule
from typing import Dict, Any, List, Union, Tuple, Optional
from collections import defaultdict
from decimal import Decimal

from ...infrastructure.persistence.excel.progress import TqdmProgressReporter
from ...domain.models.transaction import Transaction, TransactionType
from ...domain.services.wac_calculator import WACCalculator
from ...domain.models.inventory_state import InventoryState
from ...infrastructure.calendar.jalali_adapter import get_persian_month_name
from ...infrastructure.config.settings import settings

# ---------- Universal styling constants (from config.toml) -----------------
HEADER_FILL   = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
HEADER_FONT   = Font(color="FFFFFF", bold=True, size=11)
ROW_FILL_EVEN = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
ROW_FILL_ODD  = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
RED_FILL      = PatternFill(start_color=settings.red_fill, end_color=settings.red_fill, fill_type="solid")
RED_FONT      = Font(color=settings.red_font)
MONEY_FORMAT  = settings.thousand_separator_format

# Keywords that strongly suggest a column holds money
MONEY_KEYWORDS = {
    "gross profit", "avg_cost", "total_value", "total_in_price",
    "total_out_price", "in_price", "out_price", "unit_price",
    "cost", "profit", "price", "amount", "revenue", "turnover",
    "current_month_revenue", "previous_month_revenue", "change",
    "ending_stock_value", "cogs", "margin_%", "gross_margin_%"
}
# Numeric‑looking column name fragments (for automatic data bars)
NUMERIC_KEYWORDS = MONEY_KEYWORDS | {
    'quantity', 'turnover', 'days_outstanding', 'days_coverage',
    'stocks_available', 'change_%', 'ending_stock',
    'cumulative_%', 'revenue_share_%', 'percent_of_total', 'rank',
    'total_stock', '0-30 days', '31-60 days', '61-90 days',
    '91-120 days', '121-180 days', '180+ days', 'urgent_count',
    'reorder_count', 'safe_count', 'total_stock_qty'
}


def _apply_universal_styling(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    """Apply header, alternating row, money format, data bars, and red‑negative styles."""
    max_row = ws.max_row
    max_col = ws.max_column
    if max_row < 1:
        return

    # Header
    for col in range(1, max_col + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center')

    # Freeze
    if settings.freeze_top_row:
        ws.freeze_panes = 'A2'

    # Column widths
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 60)

    # Alternating row colours (skip row 1)
    for row_idx in range(2, max_row + 1):
        fill = ROW_FILL_EVEN if row_idx % 2 == 0 else ROW_FILL_ODD
        for col_idx in range(1, max_col + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if cell.fill == PatternFill():  # only if no special fill already there
                cell.fill = fill

    # Money format
    if max_row > 1:
        headers = [ws.cell(row=1, column=c).value for c in range(1, max_col + 1)]
        for col_idx, header in enumerate(headers, 1):
            if header and any(kw in str(header).lower() for kw in MONEY_KEYWORDS):
                col_letter = get_column_letter(col_idx)
                for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx, max_row=max_row):
                    for c in row:
                        if isinstance(c.value, (int, float)):
                            c.number_format = MONEY_FORMAT

    # Data bars on numeric‑looking columns
    for col_idx, header in enumerate(headers, 1):
        if header and any(kw in str(header).lower() for kw in NUMERIC_KEYWORDS):
            col_letter = get_column_letter(col_idx)
            ws.conditional_formatting.add(
                f"{col_letter}2:{col_letter}{max_row}",
                DataBarRule(start_type='min', end_type='max', color=settings.data_bar_color, showValue=True)
            )

    # Red rows for any row containing a negative number
    for row in ws.iter_rows(min_row=2, max_row=max_row):
        if any(isinstance(c.value, (int, float)) and c.value < 0 for c in row):
            for c in row:
                c.fill = RED_FILL
                c.font = RED_FONT


def _apply_meta_styling(ws: openpyxl.worksheet.worksheet.Worksheet, meta: Dict[str, Any]) -> None:
    """
    Apply per‑sheet formatting instructions from the 'meta' dictionary.
    Supported keys (all optional):
        - money_columns: list of column headers to apply thousand separator
        - color_scale: dict with 'column', 'min_color', 'max_color' (mid_color optional)
        - class_column_fill: dict with 'column' and 'colors' mapping values to hex fills
        - change_column: column name for positive green / negative red fill
        - highlight_rows: dict with 'column' and 'values' mapping values to { 'fill': hex, 'font': hex? }
        - bold_first_row_each_month: column name for month grouping (yellow fill & bold)
    """
    max_row = ws.max_row
    if max_row < 2:
        return

    # ---- Money columns specified by KPI ----------------------------------
    money_cols = meta.get('money_columns', [])
    for col_idx, header_cell in enumerate(ws[1], 1):
        if header_cell.value and header_cell.value in money_cols:
            col_letter = get_column_letter(col_idx)
            for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx, max_row=max_row):
                for c in row:
                    if isinstance(c.value, (int, float)):
                        c.number_format = MONEY_FORMAT

    # ---- Color scale (red‑yellow‑green) ----------------------------------
    color_scale = meta.get('color_scale')
    if color_scale:
        col_name = color_scale['column']
        min_c = color_scale.get('min_color', 'FF0000')
        mid_c = color_scale.get('mid_color', 'FFFF00')
        max_c = color_scale.get('max_color', '00FF00')
        for col_idx, h in enumerate(ws[1], 1):
            if h.value and col_name in str(h.value).lower():
                col_letter = get_column_letter(col_idx)
                ws.conditional_formatting.add(
                    f"{col_letter}2:{col_letter}{max_row}",
                    ColorScaleRule(start_type='min', start_color=min_c,
                                   mid_type='percentile', mid_value=50, mid_color=mid_c,
                                   end_type='max', end_color=max_c)
                )
                break

    # ---- Class column fill (single or list) ---------------------------
    class_fills = meta.get('class_column_fill')
    if class_fills:
        class_fills = [class_fills]   # wrap single dict in a list
    else:
        class_fills = meta.get('class_column_fills', [])
    for fill_def in class_fills:
        col_name = fill_def['column']
        colors = fill_def['colors']  # dict value -> hex color
        for col_idx, h in enumerate(ws[1], 1):
            if h.value and col_name in str(h.value).lower():
                for row in ws.iter_rows(min_row=2, max_row=max_row, min_col=col_idx, max_col=col_idx):
                    for c in row:
                        if c.value in colors:
                            hex_color = colors[c.value]
                            c.fill = PatternFill(start_color=hex_color, end_color=hex_color, fill_type="solid")
                break

    # ---- Change column (positive green, negative red) --------------------
    change_col = meta.get('change_column')
    if change_col:
        for col_idx, h in enumerate(ws[1], 1):
            if h.value and change_col in str(h.value).lower():
                green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
                red_fill_trend = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
                for row in ws.iter_rows(min_row=2, max_row=max_row, min_col=col_idx, max_col=col_idx):
                    for c in row:
                        if isinstance(c.value, (int, float)):
                            if c.value > 0:
                                c.fill = green_fill
                            elif c.value < 0:
                                c.fill = red_fill_trend
                break

    # ---- Highlight whole row based on a column value ---------------------
    highlight = meta.get('highlight_rows')
    if highlight:
        col_name = highlight['column']
        value_styles = highlight['values']  # dict value -> { 'fill': hex, 'font': hex? }
        col_idx = None
        for idx, h in enumerate(ws[1], 1):
            if h.value and col_name in str(h.value).lower():
                col_idx = idx
                break
        if col_idx:
            for row_idx in range(2, max_row + 1):
                cell_val = ws.cell(row=row_idx, column=col_idx).value
                if cell_val in value_styles:
                    style = value_styles[cell_val]
                    fill_hex = style.get('fill')
                    font_hex = style.get('font')
                    for c in range(1, ws.max_column + 1):
                        cell = ws.cell(row=row_idx, column=c)
                        if fill_hex:
                            cell.fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
                        if font_hex:
                            cell.font = Font(color=font_hex)

    # ---- Month separator (yellow bold first row of each month) -----------
    month_col = meta.get('bold_first_row_each_month')
    if month_col:
        col_idx = None
        for idx, h in enumerate(ws[1], 1):
            if h.value and month_col == str(h.value).lower():
                col_idx = idx
                break
        if col_idx:
            month_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
            month_font = Font(bold=True)
            previous = None
            for row_idx in range(2, max_row + 1):
                current = ws.cell(row=row_idx, column=col_idx).value
                if current != previous:
                    for c in range(1, ws.max_column + 1):
                        cell = ws.cell(row=row_idx, column=c)
                        cell.fill = month_fill
                        cell.font = month_font
                    previous = current

def _add_charts_to_sheet(ws: openpyxl.worksheet.worksheet.Worksheet, meta: Dict[str, Any]) -> None:
    """
    Create charts defined in meta['charts'].
    Each chart dict must have:
        - 'type': 'bar' or 'line'
        - 'title': chart title
        - 'y_axis': y axis label
        - 'data_col': column header of the data series to plot
        - 'position': cell where top‑left corner of chart is placed (e.g., 'E2')
    The categories are taken from the first column of the table.
    """
    charts = meta.get('charts', [])
    if not charts:
        return

    max_row = ws.max_row
    if max_row < 2:
        return

    headers = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
    cat_col_idx = 1

    for chart_def in charts:
        chart_type = chart_def.get('type', 'bar')
        data_col_name = chart_def.get('data_col')
        if not data_col_name:
            continue
        data_col_idx = None
        for idx, h in enumerate(headers, 1):
            if h == data_col_name:
                data_col_idx = idx
                break
        if data_col_idx is None:
            continue

        if chart_type == 'bar':
            chart = BarChart()
            chart.type = "col"
        elif chart_type == 'line':
            chart = LineChart()
            chart.smooth = True
        else:
            chart = BarChart()
            chart.type = "col"

        chart.title = chart_def.get('title', '')
        chart.y_axis.title = chart_def.get('y_axis', '')
        chart.x_axis.title = None
        chart.width = 18
        chart.height = 12

        cat_ref = Reference(ws, min_col=cat_col_idx, min_row=2, max_row=max_row)
        data_ref = Reference(ws, min_col=data_col_idx, min_row=1, max_row=max_row)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cat_ref)

        anchor = chart_def.get('position', 'E2')
        ws.add_chart(chart, anchor)

def export_to_excel(
    kpi_results: Dict[str, Any],
    transactions: List[Transaction],
    output_path: str,
    show_progress: bool = True
) -> None:
    """Main export function: writes all KPI data with universal + per‑sheet styling."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    progress = TqdmProgressReporter() if show_progress else None
    # Count total items for progress bar
    total_items = 0
    for sheet_content in kpi_results.values():
        if isinstance(sheet_content, dict):
            data = sheet_content.get('data', sheet_content)
            if isinstance(data, dict):
                total_items += len(data)
            elif isinstance(data, list):
                total_items += len(data)
            else:
                total_items += 1
        else:
            total_items += 1
    if progress:
        progress.start(total_items, "Writing Excel sheets")

    # ----- Write every KPI sheet -----------------------------------------
    for sheet_name, sheet_content in kpi_results.items():
        # Extract data and meta from the new format
        if isinstance(sheet_content, dict):
            meta = sheet_content.get('meta', {})
            table_data = sheet_content.get('data', sheet_content)  # fallback for plain dicts
        else:
            meta = {}
            table_data = sheet_content

        ws = wb.create_sheet(title=sheet_name[:31])

        # --- Write the table -------------------------------------------------
        if isinstance(table_data, dict) and table_data:
            sample = next(iter(table_data.values()))
            if isinstance(sample, dict):
                is_product_kpi = 'product_code' in sample
                if is_product_kpi:
                    headers = ['Product Code'] + list(sample.keys())
                    ws.append(headers)
                    for key, vals in table_data.items():
                        row_data = [key] + [vals.get(k, '') for k in headers[1:]]
                        ws.append(row_data)
                else:
                    headers = list(sample.keys())
                    ws.append(headers)
                    for key, vals in table_data.items():
                        row_data = [vals.get(k, '') for k in headers]
                        ws.append(row_data)
                if progress:
                    progress.update(len(table_data))
            else:
                ws.append(['Key', 'Value'])
                for k, v in table_data.items():
                    ws.append([k, v])
                if progress:
                    progress.update(1)
        elif isinstance(table_data, list) and table_data:
            if len(table_data) > 0 and isinstance(table_data[0], dict):
                headers = list(table_data[0].keys())
                ws.append(headers)
                for item in table_data:
                    ws.append([item.get(k, '') for k in headers])
                if progress:
                    progress.update(len(table_data))
            else:
                ws.append(['Value'])
                for item in table_data:
                    ws.append([item])
                if progress:
                    progress.update(len(table_data))
        else:
            ws.append([str(table_data)])
            if progress:
                progress.update(1)

        # --- Apply universal styling (header, alternating rows, data bars, red negatives) ---
        _apply_universal_styling(ws)

        # --- Apply per‑sheet meta styling ---------------------------------
        _apply_meta_styling(ws, meta)
        
        # --- add chart to sheet ---------------------------------
        _add_charts_to_sheet(ws, meta)

    # ===================== DASHBOARD SHEET =================================
    dash = wb.create_sheet("Dashboard", 0)

    total_revenue = sum(tx.total_price.amount for tx in transactions if tx.tx_type == TransactionType.SALE)
    total_profit = Decimal(0)
    gpwac_data = kpi_results.get('Gross Profit by WAC', {})
    if isinstance(gpwac_data, dict):
        data = gpwac_data.get('data', gpwac_data) if isinstance(gpwac_data, dict) else {}
        if isinstance(data, dict):
            for vals in data.values():
                if isinstance(vals, dict) and 'gross_profit' in vals:
                    total_profit += Decimal(str(vals['gross_profit']))
    unique_products = len({tx.product_code for tx in transactions})
    total_transactions = len(transactions)

    dash.append(["Summary Metrics"])
    dash.append(["Total Gross Profit", float(total_profit)])
    dash.append(["Total Revenue", float(total_revenue)])
    dash.append(["Number of Products", unique_products])
    dash.append(["Total Transactions", total_transactions])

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
        data = monthly_profit_data.get('data', monthly_profit_data) if isinstance(monthly_profit_data, dict) else {}
        if isinstance(data, dict):
            for row in data.values():
                if isinstance(row, dict):
                    year = row.get('year')
                    month = row.get('month')
                    profit = row.get('gross_profit', 0)
                    if year is not None and month is not None:
                        monthly_profit_dict[(year, month)] = profit

    def write_chart_data(sheet, start_row, title, data_dict, value_label) -> Tuple[int, int]:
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

    for row in dash.iter_rows(min_row=2, max_row=dash.max_row):
        for cell in row:
            if isinstance(cell.value, (int, float)):
                cell.number_format = MONEY_FORMAT
    dash.freeze_panes = 'A2'

    wb.save(output_path)
    if progress:
        progress.finish()