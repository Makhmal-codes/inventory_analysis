# src/inventory_analytics/domain/models/value_objects/jalali_date.py

import jdatetime
from dataclasses import dataclass
from functools import total_ordering

@total_ordering
@dataclass(frozen=True)
class JalaliDate:
    year: int
    month: int
    day: int

    def __post_init__(self):
        # Validate using jdatetime
        jdatetime.date(self.year, self.month, self.day)

    @classmethod
    def from_string(cls, date_str: str) -> 'JalaliDate':
        """Parse 'yyyy/mm/dd' string."""
        parts = date_str.strip().split('/')
        if len(parts) != 3:
            raise ValueError(f"Invalid date format: {date_str}")
        return cls(int(parts[0]), int(parts[1]), int(parts[2]))

    @classmethod
    def today(cls) -> 'JalaliDate':
        """Return today's date in Jalali calendar."""
        today = jdatetime.date.today()
        return cls(today.year, today.month, today.day)

    def to_jdatetime(self) -> jdatetime.date:
        return jdatetime.date(self.year, self.month, self.day)

    def __str__(self) -> str:
        return f"{self.year:04d}/{self.month:02d}/{self.day:02d}"

    def _to_tuple(self):
        return (self.year, self.month, self.day)

    def __eq__(self, other):
        if not isinstance(other, JalaliDate):
            return NotImplemented
        return self._to_tuple() == other._to_tuple()

    def __lt__(self, other):
        if not isinstance(other, JalaliDate):
            return NotImplemented
        return self._to_tuple() < other._to_tuple()

    def __hash__(self):
        return hash(self._to_tuple())