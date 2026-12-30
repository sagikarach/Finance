"""The editable movements table shared by the movements page and the month window."""

from __future__ import annotations

from typing import Callable, List

from ..models.bank_movement import BankMovement, MovementType, counts_as_transfer
from ..qt import (
    QColor,
    QComboBox,
    QHeaderView,
    Qt,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)
from ..styles import tone
from ..utils.formatting import format_currency, format_date
from ..utils.safe import QT_ERRORS
from ..widgets.category_combo import make_category_combo
from .dialog_utils import (
    DETAILS_TIP,
    FullCellDelegate,
    expectation_marker,
    open_details_from_table,
)
from .movement_editor import MovementEditor

DATE, ACCOUNT, AMOUNT, CATEGORY, TYPE, DESCRIPTION, DELETE = range(7)
_HEADERS = ["תאריך", "חשבון", "סכום", "קטגוריה", "סוג", "תיאור", "מחק"]
_DESCRIPTION_ROOM = 160


def build_movements_table(parent: QWidget, editor: MovementEditor) -> QTableWidget:
    t = QTableWidget(parent)
    t.setColumnCount(len(_HEADERS))
    t.setRowCount(0)
    t.setHorizontalHeaderLabels(_HEADERS)
    t.cellDoubleClicked.connect(
        lambda r, c: open_details_from_table(t, r, c, parent.window())
    )
    try:
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(38)
        t.setShowGrid(False)
        t.setAlternatingRowColors(False)
        t.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        t.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked)
    except QT_ERRORS:
        pass
    try:
        header = t.horizontalHeader()
        header.setStretchLastSection(False)
        mode = QHeaderView.ResizeMode
        for col in (DATE, ACCOUNT, AMOUNT):
            header.setSectionResizeMode(col, mode.ResizeToContents)
        # category/type hold combo boxes; ResizeToContents ignores the widget
        # width, so they are Fixed and sized after filling (_fit_combo_columns).
        header.setSectionResizeMode(CATEGORY, mode.Fixed)
        header.setSectionResizeMode(TYPE, mode.Fixed)
        header.setSectionResizeMode(DESCRIPTION, mode.Stretch)
        header.setSectionResizeMode(DELETE, mode.Fixed)
        t.setColumnWidth(DELETE, 80)
    except QT_ERRORS:
        pass
    t.setItemDelegateForColumn(DELETE, FullCellDelegate(t))
    editor.bind_table(t, description_col=DESCRIPTION)
    return t


def fill_movements_table(
    table: QTableWidget,
    movements: List[BankMovement],
    *,
    editor: MovementEditor,
    list_categories: Callable[[bool], List[str]],
    mark_income: bool = False,
) -> None:
    """Show ``movements``. ``mark_income`` tells income from expenses by colour,
    for a table that mixes them. A transfer's category and type are plain
    text: they are not the user's to choose."""
    with editor.loading():
        table.setRowCount(len(movements))
        categories = {income: list_categories(income) for income in (True, False)}
        for row, m in enumerate(movements):
            _fill_row(table, row, m, editor, categories, mark_income)
        _fit_combo_columns(table)
        # Do NOT call resizeColumnsToContents() here: it collapses the Stretch
        # description column until the next geometry event.
        try:
            table.resizeRowsToContents()
        except QT_ERRORS:
            pass


def _fill_row(
    table: QTableWidget,
    row: int,
    m: BankMovement,
    editor: MovementEditor,
    categories: dict[bool, List[str]],
    mark_income: bool,
) -> None:
    is_income = float(m.amount) > 0
    is_transfer = counts_as_transfer(m)

    for col in (CATEGORY, TYPE, DELETE):
        old = table.cellWidget(row, col)
        if old is not None:  # Qt deletes it later; it must not show through
            old.hide()

    texts = {
        DATE: f"{format_date(m.date)}{expectation_marker(m)}",
        ACCOUNT: str(m.account_name),
        AMOUNT: format_currency(abs(float(m.amount))),
        DESCRIPTION: m.description or "",
    }
    if is_transfer:
        texts[CATEGORY] = str(m.category or "העברה")
        texts[TYPE] = m.type.value

    for col, text in texts.items():
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        if col != DESCRIPTION:
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        if col in (DATE, ACCOUNT, AMOUNT):
            item.setToolTip(DETAILS_TIP)
        elif text:
            item.setToolTip(text)  # the column may be too narrow for it
        table.setItem(row, col, item)
    table.item(row, DATE).setData(Qt.ItemDataRole.UserRole, m.id)
    if mark_income and not is_transfer:
        color = tone.money_pos() if is_income else tone.money_neg()
        table.item(row, AMOUNT).setForeground(QColor(color))

    if is_transfer:
        table.removeCellWidget(row, CATEGORY)
        table.removeCellWidget(row, TYPE)
    else:
        for col in (CATEGORY, TYPE):  # no text left behind the pickers
            table.takeItem(row, col)
        # Hierarchical picker; label = full path, data = the stored name.
        category = make_category_combo(
            table, categories[is_income], m.category, is_income=is_income
        )
        kind = QComboBox(table)
        kind.addItems([t.value for t in MovementType])
        kind.setCurrentText(m.type.value)
        for combo in (category, kind):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        table.setCellWidget(row, CATEGORY, category)
        table.setCellWidget(row, TYPE, kind)
        category.setToolTip(category.currentText())
        category.currentTextChanged.connect(category.setToolTip)
        editor.bind_row(m, category, kind)
    table.setCellWidget(row, DELETE, editor.delete_button(m, table))


def _fit_combo_columns(table: QTableWidget) -> None:
    """Size the category/type columns to the widest combo they hold."""
    try:
        for col in (CATEGORY, TYPE):
            widths = [
                w.sizeHint().width()
                for w in (table.cellWidget(row, col) for row in range(table.rowCount()))
                if w is not None
            ]
            width = max(widths, default=0) or table.fontMetrics().horizontalAdvance(
                _HEADERS[col]
            )
            table.setColumnWidth(col, int(width) + 24)
    except QT_ERRORS:
        pass


def limit_category_column(table: QTableWidget) -> None:
    """In a narrow table, leave the description room: the category gets what its
    longest name needs, but no more than the other columns leave over."""
    try:
        combos = [
            (table.cellWidget(r, CATEGORY), table.cellWidget(r, TYPE))
            for r in range(table.rowCount())
        ]
        combos = [pair for pair in combos if None not in pair]
        if not combos:
            return
        table.setColumnWidth(TYPE, max(k.sizeHint().width() for _c, k in combos) + 4)
        table.setColumnWidth(DELETE, 64)
        taken = sum(table.columnWidth(c) for c in (DATE, ACCOUNT, AMOUNT, TYPE, DELETE))
        room = table.viewport().width() - taken - _DESCRIPTION_ROOM
        needed = max(c.sizeHint().width() for c, _k in combos) + 24
        table.setColumnWidth(CATEGORY, min(needed, max(130, room)))
    except QT_ERRORS:
        pass
