from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from .accounts import parse_iso_date
from .bank_movement import BankMovement, MovementKind, counts_as_transfer
from .category_tree import UNCLASSIFIED_NAME, CategoryTree
from ..utils.safe import PARSE_ERRORS


def _in_month(date_str: str, year: int, month: int) -> bool:
    try:
        dt = parse_iso_date(date_str)
        return dt.year == year and dt.month == month
    except PARSE_ERRORS:
        return False


def movements_for_month(
    movements: List[Any], movement_type: Any, year: int, month: int
) -> List[Any]:
    """Movements of ``movement_type`` falling in ``(year, month)`` — excluding
    transfers and the 'העברה' category — sorted newest first."""
    filtered = [
        m
        for m in movements
        if m.type == movement_type
        and _in_month(m.date, year, month)
        and not counts_as_transfer(m)
    ]
    return sorted(filtered, key=lambda x: parse_iso_date(x.date), reverse=True)


@dataclass(frozen=True)
class MovementQuery:
    """What the movements page is asked to show; an empty field is no limit."""

    text: str = ""
    month: Optional[Tuple[int, int]] = None
    account: str = ""
    category: str = ""  # a parent category includes its subcategories
    kind: Optional[MovementKind] = None
    unclassified: bool = False


def is_unclassified(movement: BankMovement, tree: CategoryTree) -> bool:
    """An income or expense nobody has given a category yet."""
    if counts_as_transfer(movement):
        return False
    name = str(movement.category or "").strip()
    return not name or name == UNCLASSIFIED_NAME or tree.is_unclassified(name)


def _matches_word(movement: BankMovement, word: str, haystack: str) -> bool:
    if word in haystack:
        return True
    # A number finds an amount: "120" finds 120.00 and 120.90, "120.9" only the latter.
    try:
        number = abs(float(word.replace(",", "").replace("₪", "")))
    except ValueError:
        return False
    amount = abs(float(movement.amount))
    return abs(amount - number) < 0.005 or ("." not in word and int(amount) == number)


def search_movements(
    movements: List[BankMovement], query: MovementQuery, tree: CategoryTree
) -> List[BankMovement]:
    """The movements that fit every part of ``query``, newest first."""
    words = query.text.casefold().split()
    names = set(tree.descendant_names(query.category)) if query.category else set()

    def fits(m: BankMovement) -> bool:
        if query.month is not None and not _in_month(m.date, *query.month):
            return False
        if query.account and str(m.account_name) != query.account:
            return False
        if names and str(m.category or "").strip() not in names:
            return False
        if query.kind is not None and m.kind != query.kind:
            return False
        if query.unclassified and not is_unclassified(m, tree):
            return False
        if words:
            parent = tree.parent_of(str(m.category or ""))
            haystack = " ".join(
                str(x or "")
                for x in (m.description, m.category, parent and parent.name, m.account_name)
            ).casefold()
            return all(_matches_word(m, w, haystack) for w in words)
        return True

    return sorted(
        (m for m in movements if fits(m)), key=lambda m: parse_iso_date(m.date), reverse=True
    )
