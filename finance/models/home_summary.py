"""The home page's cards: this month next to a usual month. No Qt here."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Optional, Tuple

from .accounts import parse_iso_date
from .bank_movement import BankMovement, MovementType
from ..utils.safe import PARSE_ERRORS

USUAL_MONTHS = 6


@dataclass(frozen=True)
class MonthFigures:
    """One month's money. One-time movements are kept apart: a single one can
    be larger than everything else in the month."""

    income: float = 0.0
    spent: float = 0.0
    one_time_income: float = 0.0
    one_time_spent: float = 0.0

    @property
    def left(self) -> float:
        return self.income - self.spent


def _figures_by_month(movements: Iterable[BankMovement]) -> Dict[Tuple[int, int], MonthFigures]:
    sums: Dict[Tuple[int, int], Dict[str, float]] = {}
    for m in movements:
        try:
            if m.counts_as_transfer:
                continue
            day = parse_iso_date(m.date)
            amount = float(m.amount)
        except PARSE_ERRORS:
            continue
        field = "income" if amount > 0 else "spent"
        if m.type == MovementType.ONE_TIME:
            field = f"one_time_{field}"
        month = sums.setdefault((day.year, day.month), {})
        month[field] = month.get(field, 0.0) + abs(amount)
    return {key: MonthFigures(**values) for key, values in sums.items()}


def month_and_usual(
    movements: Iterable[BankMovement], year: int, month: int
) -> Tuple[MonthFigures, Optional[MonthFigures]]:
    """The month's figures, and the average of the ``USUAL_MONTHS`` months
    before it. Months without any movement are not counted (nothing was entered
    then); None when there is nothing to compare with."""
    by_month = _figures_by_month(movements)
    index = year * 12 + month - 1
    keys = [((index - back) // 12, (index - back) % 12 + 1) for back in range(1, USUAL_MONTHS + 1)]
    past = [by_month[k] for k in keys if k in by_month]
    usual = None
    if past:
        usual = MonthFigures(
            income=sum(p.income for p in past) / len(past),
            spent=sum(p.spent for p in past) / len(past),
        )
    return by_month.get((year, month), MonthFigures()), usual
