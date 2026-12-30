"""The movement windows: edits are stored at once, a delete can be undone, and
nothing is changed or deleted by accident."""

import os
import time

import pytest

pytest.importorskip("PySide6")

from finance.data.action_history_provider import JsonFileActionHistoryProvider  # noqa: E402
from finance.data.bank_movement_provider import JsonFileBankMovementProvider  # noqa: E402
from finance.models.bank_movement import BankMovement, MovementType  # noqa: E402
from finance.models.bank_movement_service import BankMovementService  # noqa: E402
from finance.qt import QApplication, QPushButton, Qt  # noqa: E402
from finance.ui.account_movements_dialog import AccountMovementsDialog  # noqa: E402
from finance.ui.bank_movement_dialog import BankMovementDialog, MovementKindOptions  # noqa: E402
from finance.ui.month_movements_dialog import MonthMovementsDialog  # noqa: E402
from finance.ui.sibus_expenses_dialog import SibusExpensesDialog  # noqa: E402
from finance.utils.formatting import format_date  # noqa: E402

CATEGORIES = ["מזון", "דלק"]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def service(app, tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    svc = BankMovementService(JsonFileBankMovementProvider(), JsonFileActionHistoryProvider())
    svc.movement_provider.save_movements([
        BankMovement(id=i, amount=-a, date=d, account_name="בנק", category="מזון",
                     type=MovementType.MONTHLY, description=i)
        for i, a, d in (("a", 10, "2026-12-03"), ("b", 20, "2026-12-02"), ("c", 30, "2026-11-01"))
    ])
    monkeypatch.setattr(BankMovementService, "list_categories", lambda self, _i: CATEGORIES)
    return svc


def _open(kind, svc, changes):
    accounts = {"getter": lambda: [], "setter": lambda _a: None}
    if kind == "month":
        dlg = MonthMovementsDialog(
            year=2026, month=12, movement_service=svc, on_saved=lambda: changes.append(1),
            on_delete_movement=lambda mid: svc.delete_movement([], movement_id=mid),
        )
        return dlg, dlg._expense_table, (3, 4, 5, 6)
    common = dict(
        account_name="בנק", movement_service=svc, accounts_getter=accounts["getter"],
        accounts_setter=accounts["setter"], on_changed=lambda: changes.append(1),
    )
    if kind == "account":
        dlg = AccountMovementsDialog(
            income_categories=CATEGORIES, outcome_categories=CATEGORIES, **common
        )
        return dlg, dlg._table, (3, 4, 5, 6)
    dlg = SibusExpensesDialog(categories=CATEGORIES, **common)
    return dlg, dlg._table, (2, 3, 4, 5)


def _stored(svc):
    return {m.id: m for m in svc.list_movements()}


def _choose(combo, text):
    index = next(i for i in range(combo.count()) if combo.itemText(i) == text)
    combo.setCurrentIndex(index)
    combo.activated.emit(index)


@pytest.fixture(params=["month", "account", "sibus"])
def window(request, service):
    changes = []
    dlg, table, cols = _open(request.param, service, changes)
    dlg.show()
    yield dlg, table, cols, service, changes
    dlg.close()


def test_every_edit_is_stored_at_once(window):
    dlg, table, (cat, kind, desc, _), svc, changes = window
    _choose(table.cellWidget(0, cat), "דלק")
    assert _stored(svc)["a"].category == "דלק"
    _choose(table.cellWidget(0, kind), "שנתי")
    assert _stored(svc)["a"].type == MovementType.YEARLY
    table.item(0, desc).setText("חדש")
    assert _stored(svc)["a"].description == "חדש"
    # the other rows are untouched, and the page behind refreshes once, on close
    assert _stored(svc)["b"].category == "מזון" and changes == []
    dlg.reject()
    assert changes == [1]


def test_description_still_being_typed_is_stored_on_close(window, app):
    dlg, table, (_, _, desc, _), svc, _changes = window
    dlg.activateWindow()
    app.processEvents()
    table.setCurrentCell(0, desc)
    table.editItem(table.item(0, desc))
    editor = dlg.focusWidget()
    editor.setText("באמצע הקלדה")
    dlg.close()
    assert _stored(svc)["a"].description == "באמצע הקלדה"


def test_delete_can_be_undone(window):
    dlg, table, (*_, delete), svc, _changes = window
    before, rows = _stored(svc), table.rowCount()
    table.cellWidget(0, delete).click()
    assert table.rowCount() == rows - 1 and not dlg._editor.undo_btn.isHidden()
    dlg._editor.undo_btn.click()
    assert table.rowCount() == rows and dlg._editor.undo_btn.isHidden()
    dlg.reject()
    assert _stored(svc) == before
    assert svc.history_provider.list_history() == []


def test_delete_is_final_on_close_on_timeout_and_on_the_next_delete(window, app):
    dlg, table, (*_, delete), svc, _changes = window
    table.cellWidget(0, delete).click()
    assert "a" in _stored(svc)
    table.cellWidget(0, delete).click()  # "b": the offer for "a" ends
    assert set(_stored(svc)) == {"b", "c"}
    dlg._editor._timer.start(1)
    deadline = time.time() + 5
    while "b" in _stored(svc) and time.time() < deadline:
        app.processEvents()
    assert set(_stored(svc)) == {"c"}
    svc.movement_provider.save_movements([])


def test_closing_right_after_a_delete_deletes(window):
    dlg, table, (*_, delete), svc, _changes = window
    table.cellWidget(0, delete).click()
    dlg.close()
    assert set(_stored(svc)) == {"b", "c"}


def test_enter_and_the_wheel_change_nothing(window, app):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest

    dlg, table, (cat, kind, *_), svc, _changes = window
    before = _stored(svc)
    assert not [b for b in dlg.findChildren(QPushButton) if b.autoDefault() and b.text() in ("מחק", "סגור")]
    QTest.keyClick(dlg, Qt.Key.Key_Return)
    for col in (cat, kind):
        QApplication.sendEvent(table.cellWidget(0, col), QWheelEvent(
            QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120),
            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase, False,
        ))
    app.processEvents()
    assert dlg.isVisible() and _stored(svc) == before


def test_changing_month_keeps_edits(service):
    dlg, table, (cat, *_) = _open("month", service, [])
    _choose(table.cellWidget(0, cat), "דלק")
    dlg._shift_month(-1)
    dlg._shift_month(1)
    assert table.cellWidget(0, cat).currentText() == "דלק"
    dlg.reject()


def test_new_movements_default_to_monthly(app):
    def default(is_income):
        options = MovementKindOptions(CATEGORIES)
        return BankMovementDialog([], lambda _i: options, is_income)._type_combo.currentData()

    assert default(False) == MovementType.MONTHLY
    assert default(True) == MovementType.MONTHLY


def test_format_date():
    assert format_date("2026-12-03") == "03/12/2026"
    assert format_date("") == "" and format_date("אתמול") == "אתמול"


def test_last_sync_text(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from finance.models import last_sync as ls

    session = SimpleNamespace(is_logged_in=True, workspace_id="w")
    monkeypatch.setattr(ls, "FirebaseSessionStore", lambda: SimpleNamespace(load=lambda: session))
    monkeypatch.setattr(ls, "account_firebase_dir", lambda: tmp_path)
    assert ls.last_sync_text() == ""  # never synced
    path = tmp_path / "last_sync_profile.json"
    path.write_text('{"workspace_id": "w"}')
    os.utime(path, (1000, 1000))
    assert ls.last_sync_text(now=1010) == "סונכרן עכשיו"
    assert ls.last_sync_text(now=1000 + 5 * 60) == "סונכרן לפני 5 דק׳"
    assert ls.last_sync_text(now=1000 + 3 * 3600) == "סונכרן לפני 3 שעות"
    session.workspace_id = "other"
    assert ls.last_sync_text() == ""
    session.workspace_id, session.is_logged_in = "w", False
    assert ls.last_sync_text() == ""
