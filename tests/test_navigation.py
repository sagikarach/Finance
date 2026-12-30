"""The grouped menu, and the one way to add a movement."""

import pytest

pytest.importorskip("PySide6")

from finance.models.accounts import BankAccount  # noqa: E402
from finance.models.bank_movement import BankMovement  # noqa: E402
from finance.qt import QApplication, QColor, QLabel, QPixmap, QPushButton  # noqa: E402
from finance.ui.bank_movement_dialog import (  # noqa: E402
    BankMovementDialog,
    MovementKindOptions,
)

KINDS = {False: ["מזון", "דלק"], True: ["משכורת", "החזר"]}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(app):
    def options(is_income):
        found = "החזר" if is_income else "דלק"
        return MovementKindOptions(
            KINDS[is_income], None, lambda text, _amount: found if text == "מוכר" else None
        )

    account = BankAccount(name="בנק", total_amount=0.0, is_liquid=True, active=True)
    d = BankMovementDialog([account], options)
    yield d
    d.deleteLater()


def _names(d):
    combo = d._category_combo
    return [combo.itemData(i) for i in range(combo.count() - 1)]  # last: add a category


def _pick(d, name):
    index = d._category_combo.findData(name)
    d._category_combo.setCurrentIndex(index)
    d._on_category_activated(index)


def _add(d):
    next(b for b in d.findChildren(QPushButton) if b.text() == "הוסף").click()
    return d.get_movement()


def test_starts_as_an_expense(dialog):
    dialog._amount_edit.setText("50")
    _pick(dialog, "דלק")
    m = _add(dialog)
    assert (m.amount, m.category) == (-50, "דלק")


def test_switching_keeps_what_was_typed(dialog):
    dialog._amount_edit.setText("1,200")
    dialog._description_edit.setText("בונוס")
    _pick(dialog, "דלק")
    dialog._income_btn.click()
    assert _names(dialog) == KINDS[True]
    _pick(dialog, "החזר")
    dialog._expense_btn.click()
    assert _names(dialog) == KINDS[False]
    assert dialog._category_combo.currentData() == "דלק"
    dialog._income_btn.click()
    m = _add(dialog)
    assert (m.amount, m.category, m.description) == (1200, "החזר", "בונוס")


def test_switching_suggests_from_the_new_kind(dialog):
    dialog._description_edit.setText("מוכר")
    dialog._apply_suggestion()
    assert dialog._category_combo.currentData() == "דלק"
    dialog._income_btn.click()
    assert dialog._category_combo.currentData() == "החזר"


def test_menu_is_grouped(app):
    from finance.pages.home_page import HomePage

    page = HomePage(navigate=lambda _r: None)
    layout = page._sidebar._scroll.layout
    seen = []
    for i in range(layout.count()):
        w = layout.itemAt(i).widget()
        if isinstance(w, QLabel):
            seen.append(w.text())
        elif w is not None and w is not page._sidebar._avatar._firebase_accounts_list:
            buttons = [w] if isinstance(w, QPushButton) else w.findChildren(QPushButton)
            seen += [b.text() for b in buttons if b.objectName().startswith("SidebarNavButton")]
    assert seen == [
        "לוח בקרה",
        "יומיום", "תנועות", "חשבונות", "חסכונות",
        "סיכומים", "סיכום חודשי", "סיכום שנתי",
        "תכנון", "אירועים", "תשלומים", "נכסים", "ביטוחים",
    ]
    page.deleteLater()


@pytest.mark.parametrize("amount", [70.0, -70.0])
def test_button_and_shortcut_add_a_movement(app, monkeypatch, amount):
    from finance.data.bank_movement_provider import JsonFileBankMovementProvider
    from finance.models.bank_movement import MovementType
    from finance.pages import base_page
    from finance.ui import main_window

    # Neither the old sample files in ./data nor the network belong in a test.
    monkeypatch.setattr(main_window, "migrate_legacy_accounts_data", lambda: False)
    monkeypatch.setattr(main_window.MainWindow, "_maybe_start_startup_pull_sync", lambda self: None)

    monkeypatch.setattr(
        JsonFileBankMovementProvider, "list_categories_for_type", lambda self, kind: KINDS[kind]
    )
    offered = []

    class Filled:
        def __init__(self, _accounts, options_for, parent=None):
            offered.append({kind: options_for(kind).categories for kind in KINDS})

        def exec(self):
            return 1

        def get_movement(self):
            return BankMovement(amount=amount, date="2026-12-01", account_name="בנק",
                                category="אחר", type=MovementType.MONTHLY)

    monkeypatch.setattr(base_page, "BankMovementDialog", Filled)
    from finance.data.provider import JsonFileAccountsProvider

    account = BankAccount(name="בנק", total_amount=500.0, is_liquid=True, active=True,
                          baseline_amount=500.0)
    JsonFileAccountsProvider().save_bank_accounts([account])
    window = main_window.MainWindow()
    page = window._stack.currentWidget()
    assert window._new_movement_action.shortcut().toString() == "Ctrl+N"
    window._new_movement_action.trigger()
    page._bank_actions.add_button.click()
    stored = page._bank_movement_service.list_movements()
    assert [m.amount for m in stored] == [amount, amount]
    assert offered == [KINDS, KINDS]
    window.deleteLater()


def test_small_avatar_keeps_the_stored_picture(app, tmp_path):
    from finance.pages.home_page import HomePage
    from finance.utils.app_paths import avatars_data_dir

    picture = QPixmap(300, 200)
    picture.fill(QColor("#336699"))
    source = tmp_path / "me.png"
    picture.save(str(source))
    page = HomePage()
    avatar = page._sidebar._avatar
    assert avatar.set_avatar_from_path(str(source))
    avatar.refresh()
    avatar.refresh()
    stored = QPixmap(str(avatars_data_dir() / "user_avatar.png"))
    assert min(stored.width(), stored.height()) == 72
    assert avatar._avatar_label.width() == 40
    page.deleteLater()
