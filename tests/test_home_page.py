"""The home page: this month against a usual one."""

from datetime import date

import pytest

from finance.models.bank_movement import BankMovement, MovementType
from finance.models.home_summary import month_and_usual


def _mv(mid, amount, day, category="מזון", type=MovementType.MONTHLY, **extra):
    return BankMovement(id=mid, amount=amount, date=day, category=category,
                        account_name="בנק", type=type, **extra)


def test_month_against_usual():
    now, usual = month_and_usual([
        _mv("a", 1000, "2026-01-01"), _mv("b", -400, "2026-01-02"),
        _mv("c", -5000, "2026-01-03", type=MovementType.ONE_TIME),
        _mv("d", -70, "2026-01-04", is_transfer=True),
        _mv("e", 900, "2025-12-01"), _mv("f", -300, "2025-12-02"),
        _mv("g", -9999, "2025-12-03", type=MovementType.ONE_TIME),
        _mv("h", 1100, "2025-07-01"), _mv("i", -500, "2025-07-02"),  # months between are empty
        _mv("j", 77777, "2025-06-01"),  # seven months back: too old
    ], 2026, 1)
    assert (now.income, now.spent, now.left, now.one_time_spent) == (1000, 400, 600, 5000)
    assert usual is not None
    assert (usual.income, usual.spent, usual.left) == (1000, 400, 600)


def test_no_usual_month_without_history():
    now, usual = month_and_usual([], 2026, 1)
    assert now.left == 0 and usual is None


def test_cards_and_refresh_after_adding(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    from finance.data.bank_movement_provider import JsonFileBankMovementProvider
    from finance.pages.home_page import HomePage
    from finance.qt import QApplication, QLabel, QWidget

    app = QApplication.instance() or QApplication([])
    today = date.today().isoformat()
    JsonFileBankMovementProvider().save_movements([
        _mv("a", 100, today), _mv("b", -30, today),
        _mv("c", -500, today, type=MovementType.ONE_TIME),
    ])
    page = HomePage()
    page.on_route_activated()

    def texts():
        return [w.text() for w in page.findChildren(QLabel)]

    assert {"₪100", "₪30", "₪70"} <= set(texts())
    card = page.findChild(QWidget, "MonthExpenseCard")
    assert card.toolTip() == "לא כולל ₪500 חד־פעמי"
    page._save_and_refresh_accounts()  # what adding a movement does
    assert texts().count("סה״כ שווי") == 1  # no old cards left behind
    page.grab()
    page.deleteLater()
    app.processEvents()
