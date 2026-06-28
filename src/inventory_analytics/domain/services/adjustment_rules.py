# src/inventory_analytics/domain/services/adjustment_rules.py

from ..models.transaction import Transaction, TransactionType

class AdjustmentRules:
    @staticmethod
    def determine_tx_type(
        in_qty: float,
        out_qty: float,
        description: str = "",   # kept for compatibility, ignored
        flag: str = ""            # kept for compatibility, ignored
    ) -> TransactionType:
        if in_qty > 0 and out_qty == 0:
            return TransactionType.PURCHASE
        elif out_qty > 0 and in_qty == 0:
            return TransactionType.SALE
        else:
            raise ValueError(
                f"Invalid row: both in and out must not be simultaneously non‑zero. "
                f"in={in_qty}, out={out_qty}"
            )