# src/inventory_analytics/presentation/cli/commands/analyze.py

import typer
from pathlib import Path
from ....application.use_cases.load_data import load_transactions
from ....application.use_cases.compute_all_kpis import compute_all_kpis
from ....application.use_cases.export_reports import export_to_excel


def analyze(
    input_file: str = typer.Argument(..., help="Path to input Excel file"),
    output_file: str = typer.Option("output.xlsx", "-o", help="Output Excel file"),
    no_progress: bool = typer.Option(False, "--no-progress", help="Disable progress bar"),
):
    """Analyze inventory data and export KPIs to Excel."""
    if not Path(input_file).exists():
        typer.echo(f"Error: File {input_file} not found.")
        raise typer.Exit(code=1)

    typer.echo(f"Loading transactions from {input_file}...")
    txns = load_transactions(input_file, show_progress=not no_progress)
    typer.echo(f"Loaded {len(txns)} transactions.")

    typer.echo("Computing all KPIs...")
    results = compute_all_kpis(txns)

    typer.echo(f"Exporting results to {output_file}...")
    export_to_excel(results, txns, output_file, show_progress=not no_progress)   # pass transactions
    typer.echo("Done!")