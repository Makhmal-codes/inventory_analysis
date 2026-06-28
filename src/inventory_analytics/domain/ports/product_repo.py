from abc import ABC, abstractmethod
from typing import List, Iterator
from ..models.transaction import Transaction

class ITransactionRepository(ABC):
    @abstractmethod
    def load_transactions(self) -> Iterator[Transaction]:
        """Load transactions from data source, yielding one by one."""
        ...