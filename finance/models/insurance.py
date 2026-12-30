"""Insurance policies and the expenses that pay for them (pure, Qt-free).

A policy is linked to bank movements in two ways:

* **Picked** — ``linked_movement_ids``: the user chose the expense.
* **Automatic** — ``vendor_query``: any expense whose description contains the
  text, now or in the future, except the ones in ``excluded_movement_ids``.

One expense belongs to at most one policy (see :func:`assign_movements`), so
totals over several policies never count the same money twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from enum import StrEnum
from typing import Dict, Iterable, List, Optional
import uuid

from .bank_movement import BankMovement
from .mortgage_math import average_monthly
from .movement_matching import match_movements, normalize_text
from ..utils.safe import PARSE_ERRORS

# One yearly cycle, counted back from the latest payment. 11 months rather than
# 12, so that two yearly payments a few days less than a year apart are not both
# counted, while a premium split into monthly charges is still summed in full.
_YEARLY_CYCLE_MONTHS = 11


def generate_insurance_id() -> str:
    return str(uuid.uuid4())


class InsuranceKind(StrEnum):
    CAR = "רכב"
    HOME = "דירה"
    HEALTH = "בריאות"
    LIFE = "חיים"
    TRAVEL = "נסיעות"
    OTHER = "אחר"


class PremiumFrequency(StrEnum):
    MONTHLY = "חודשי"
    YEARLY = "שנתי"


@dataclass(frozen=True)
class Insurance:
    id: str = field(default_factory=generate_insurance_id)
    name: str = ""
    kind: InsuranceKind = InsuranceKind.OTHER
    provider: str = ""
    policy_number: str = ""
    premium: float = 0.0  # the expected charge, per ``frequency``
    frequency: PremiumFrequency = PremiumFrequency.MONTHLY
    renewal_date: str = ""  # ISO date, or "" when unknown
    vendor_query: str = ""
    linked_movement_ids: List[str] = field(default_factory=list)
    excluded_movement_ids: List[str] = field(default_factory=list)
    notes: str = ""
    archived: bool = False

    def days_to_renewal(self, today: Optional[date] = None) -> Optional[int]:
        """Days until the renewal date (negative once passed), None if unset."""
        try:
            when = date.fromisoformat(str(self.renewal_date or "")[:10])
        except PARSE_ERRORS:
            return None
        return (when - (today or date.today())).days

    def cost(self, payments: List[BankMovement]) -> "InsuranceCost":
        """What the policy costs: from its linked ``payments`` when there are
        any, otherwise from the typed premium."""
        paid = sorted(payments, key=lambda m: str(m.date))
        yearly_plan = self.frequency == PremiumFrequency.YEARLY
        if not paid:
            premium = abs(float(self.premium or 0.0))
            monthly = premium / 12.0 if yearly_plan else premium
        elif yearly_plan:
            monthly = _latest_cycle_total(paid) / 12.0
        else:
            monthly = float(average_monthly(paid)[0])
        return InsuranceCost(
            monthly=monthly,
            yearly=monthly * 12.0,
            total_paid=sum(-float(m.amount) for m in paid),
            payments=paid,
        )


@dataclass(frozen=True)
class InsuranceCost:
    monthly: float
    yearly: float
    total_paid: float
    payments: List[BankMovement]  # oldest first

    @property
    def is_actual(self) -> bool:
        """True when derived from real expenses, False for the typed premium."""
        return bool(self.payments)

    @property
    def last_payment(self) -> Optional[BankMovement]:
        return self.payments[-1] if self.payments else None


@dataclass(frozen=True)
class InsuranceSummary:
    """Headline over the active policies."""

    monthly: float
    yearly: float
    paid_this_year: float  # calendar year, archived policies included
    count: int


def _months_index(iso: str) -> int:
    d = date.fromisoformat(str(iso)[:10])
    return d.year * 12 + d.month


def _latest_cycle_total(payments: List[BankMovement]) -> float:
    try:
        last = _months_index(payments[-1].date)
    except PARSE_ERRORS:
        return -float(payments[-1].amount)
    total = 0.0
    for m in payments:
        try:
            if last - _months_index(m.date) < _YEARLY_CYCLE_MONTHS:
                total += -float(m.amount)
        except PARSE_ERRORS:
            continue
    return total


def is_linkable(movement: BankMovement) -> bool:
    """Only real expenses can pay for a policy."""
    return float(movement.amount) < 0 and not movement.counts_as_transfer


def assign_movements(
    insurances: Iterable[Insurance], movements: Iterable[BankMovement]
) -> Dict[str, List[BankMovement]]:
    """Each policy's expenses, every expense going to at most one policy.

    A picked link always beats an automatic one. Between automatic matches the
    longer (more specific) text wins, then an active policy over an archived one.
    """
    policies = list(insurances)
    expenses = [m for m in movements if is_linkable(m)]
    out: Dict[str, List[BankMovement]] = {p.id: [] for p in policies}

    picked: Dict[str, str] = {}
    for p in policies:
        for mid in p.linked_movement_ids:
            picked.setdefault(mid, p.id)
    free: List[BankMovement] = []
    for m in expenses:
        owner = picked.get(m.id)
        if owner is None:
            free.append(m)
        else:
            out[owner].append(m)

    by_priority = sorted(
        policies, key=lambda p: (-len(normalize_text(p.vendor_query)), p.archived)
    )
    for p in by_priority:
        found = match_movements(
            free, vendor_query=p.vendor_query, excluded_ids=p.excluded_movement_ids
        )
        if found:
            out[p.id].extend(found)
            taken = {m.id for m in found}
            free = [m for m in free if m.id not in taken]

    for rows in out.values():
        rows.sort(key=lambda m: str(m.date))
    return out


def with_links(
    policy: Insurance, *, link: Iterable[str] = (), unlink: Iterable[str] = ()
) -> Insurance:
    """``policy`` with expenses linked / unlinked. An unlinked expense is also
    excluded, so the policy's search text does not bring it straight back."""
    add = [str(x) for x in link if str(x).strip()]
    drop = [str(x) for x in unlink if str(x).strip()]
    linked = [x for x in policy.linked_movement_ids if x not in drop]
    linked += [x for x in dict.fromkeys(add) if x not in linked]
    excluded = [x for x in policy.excluded_movement_ids if x not in add]
    excluded += [x for x in dict.fromkeys(drop) if x not in excluded]
    return replace(policy, linked_movement_ids=linked, excluded_movement_ids=excluded)


def common_description(movements: Iterable[BankMovement]) -> str:
    """The description shared by all ``movements`` ("" if they differ or there
    are none) — a good automatic-link text for the policy's future charges."""
    texts = {normalize_text(m.description or "") for m in movements}
    return texts.pop() if len(texts) == 1 else ""


def summarize(
    insurances: Iterable[Insurance],
    assigned: Dict[str, List[BankMovement]],
    today: Optional[date] = None,
) -> InsuranceSummary:
    year = str((today or date.today()).year)
    monthly = yearly = paid = 0.0
    count = 0
    for p in insurances:
        cost = p.cost(assigned.get(p.id, []))
        paid += sum(-float(m.amount) for m in cost.payments if str(m.date)[:4] == year)
        if p.archived:
            continue
        count += 1
        monthly += cost.monthly
        yearly += cost.yearly
    return InsuranceSummary(monthly=monthly, yearly=yearly, paid_this_year=paid, count=count)
