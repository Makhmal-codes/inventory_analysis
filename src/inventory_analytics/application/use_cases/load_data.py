from ...infrastructure.persistence.excel.loader import ExcelLoader
from ...infrastructure.persistence.excel.progress import TqdmProgressReporter
from typing import List
from ...domain.models.transaction import Transaction

def load_transactions(file_path: str, show_progress: bool = True) -> List[Transaction]:
    loader = ExcelLoader(file_path)
    progress = TqdmProgressReporter() if show_progress else None
    transactions = list(loader.to_transactions(progress))
    loader.close()
    return transactions