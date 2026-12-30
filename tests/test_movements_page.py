"""The movements page: finding movements, and editing them without losing work."""

import pytest

from finance.models.bank_movement import BankMovement, MovementKind, MovementType
from finance.models.category_tree import CategoryTree, default_outcome_nodes
from finance.models.movement_filters import MovementQuery, search_movements

TREE = CategoryTree(default_outcome_nodes())
PARENT = next(n.name for n in TREE.nodes if TREE.children_of(n.name))
CHILD = TREE.children_of(PARENT)[0].name


def _mv(mid, amount, date, category, account="בנק", description=None, **extra):
    return BankMovement(id=mid, amount=amount, date=date, category=category,
                        account_name=account, type=MovementType.MONTHLY,
                        description=description, **extra)


MOVEMENTS = [
    _mv("old", -120.9, "2026-11-01", PARENT, description="Super Market"),
    _mv("new", -50, "2026-12-05", CHILD, account="אשראי"),
    _mv("pay", 9000, "2026-12-01", "משכורת"),
    _mv("move", -500, "2026-12-02", "העברה", is_transfer=True),
    _mv("none", -10, "2026-12-03", ""),
    _mv("todo", -11, "2026-12-04", "טרם סווג"),
]


@pytest.mark.parametrize("query, expected", [
    ({}, ["new", "todo", "none", "move", "pay", "old"]),
    ({"month": (2026, 11)}, ["old"]),
    ({"account": "אשראי"}, ["new"]),
    ({"category": PARENT}, ["new", "old"]),
    ({"category": CHILD}, ["new"]),
    ({"kind": MovementKind.INCOME}, ["pay"]),
    ({"kind": MovementKind.TRANSFER}, ["move"]),
    ({"kind": MovementKind.EXPENSE, "month": (2026, 12)}, ["new", "todo", "none"]),
    ({"unclassified": True}, ["todo", "none"]),
    ({"text": "market SUPER"}, ["old"]),
    ({"text": "120"}, ["old"]),
    ({"text": "120.5"}, []),
    ({"text": "9,000"}, ["pay"]),
    ({"text": "nothing"}, []),
])
def test_search(query, expected):
    assert [m.id for m in search_movements(MOVEMENTS, MovementQuery(**query), TREE)] == expected


@pytest.fixture
def page(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    from finance.data.bank_movement_provider import JsonFileBankMovementProvider
    from finance.pages import movements_page as mp
    from finance.qt import QApplication

    monkeypatch.setattr(mp, "PAGE_ROWS", 4)
    monkeypatch.setattr(
        JsonFileBankMovementProvider, "list_categories_for_type", lambda self, _i: ["מזון", "דלק"]
    )
    app = QApplication.instance() or QApplication([])
    JsonFileBankMovementProvider().save_movements(MOVEMENTS)
    p = mp.MovementsPage()
    p.on_route_activated()
    yield p
    p.deleteLater()
    app.processEvents()


def _ids(page):
    from finance.qt import Qt

    t = page._table
    return [t.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in range(t.rowCount())]


def _stored(page):
    return {m.id: m for m in page._bank_movement_service.list_movements()}


def _pick(combo, text):
    combo.setCurrentIndex(combo.findText(text))
    combo.activated.emit(combo.currentIndex())


def test_rows_are_shown_in_portions_and_filters_apply(page):
    assert _ids(page) == ["new", "todo", "none", "move"]
    page._more_btn.click()
    assert _ids(page) == ["new", "todo", "none", "move", "pay", "old"]
    assert page._more_btn.isHidden()

    _pick(page._month, "נובמבר 2026")
    assert _ids(page) == ["old"]
    page._search.setText("zzz")
    page._apply_filters()
    assert page._body.currentWidget() is page._no_match
    page._no_match.button.click()
    assert _ids(page) == ["new", "todo", "none", "move"]
    assert page._search.text() == ""


def test_classifying_keeps_the_row_and_updates_the_count(page):
    page._unclassified.click()
    assert _ids(page) == ["todo", "none"]
    assert "(2)" in page._unclassified.text()
    _pick(page._table.cellWidget(0, 3), "דלק")
    assert _stored(page)["todo"].category == "דלק"
    assert _ids(page) == ["todo", "none"]
    assert "(1)" in page._unclassified.text()
    page.on_route_activated()
    assert _ids(page) == ["none"]


def test_transfer_category_is_plain_text(page):
    assert page._table.cellWidget(3, 3) is None
    assert page._table.item(3, 3).text() == "העברה"
    # The row that takes its place after a delete gets its pickers back.
    page._table.cellWidget(0, 6).click()
    assert _ids(page)[2] == "move"
    assert page._table.cellWidget(2, 3) is None
    assert page._table.cellWidget(3, 3) is not None


def test_delete_can_be_undone_and_is_stored_when_leaving(page):
    from finance.qt import QLabel, QStackedWidget
    from finance.ui.router import Router

    stack = QStackedWidget()
    router = Router(stack)
    router.register("movements", lambda: page)
    router.register("home", lambda: QLabel())
    router.navigate("movements")

    page._table.cellWidget(0, 6).click()
    assert "new" not in _ids(page) and "new" in _stored(page)
    router.navigate("movements")  # a sync refreshes the shown page: still undoable
    page._editor.undo_btn.click()
    assert "new" in _ids(page)

    page._table.cellWidget(0, 6).click()
    router.navigate("home")
    assert "new" not in _stored(page)
    stack.removeWidget(page)
    page.setParent(None)


def test_rebuilding_keeps_the_filter_and_stores_the_delete(page):
    page._unclassified.click()
    page._table.cellWidget(0, 6).click()
    page._on_theme_changed(True)
    assert "todo" not in _stored(page)
    assert _ids(page) == ["none"]
    assert page._unclassified.isChecked()
