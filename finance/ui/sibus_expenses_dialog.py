from __future__ import annotations

from typing import Callable, List, Optional

from ..models.accounts import parse_iso_date
from ..models.accounts import MoneyAccount
from ..models.bank_movement import BankMovement, MovementType, counts_as_transfer
from ..models.bank_movement_service import BankMovementService
from ..qt import (
    QComboBox,
    QDialog,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    Qt,
    QVBoxLayout,
    QWidget,
)
from .dialog_utils import FullCellDelegate, setup_standard_rtl_dialog
from .movement_editor import MovementEditor
from ..utils.formatting import format_currency, format_date
from ..widgets.category_combo import make_category_combo
from ..utils.safe import QT_ERRORS


class SibusExpensesDialog(QDialog):
    def __init__(
        self,
        *,
        account_name: str,
        movement_service: BankMovementService,
        categories: List[str],
        accounts_getter: Callable[[], List[MoneyAccount]],
        accounts_setter: Callable[[List[MoneyAccount]], None],
        parent: Optional[QWidget] = None,
        on_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._account_name = str(account_name or "").strip()
        self._movement_service = movement_service
        self._categories = list(categories or [])
        self._accounts_getter = accounts_getter
        self._accounts_setter = accounts_setter
        self._on_changed = on_changed
        self._editor = MovementEditor(
            self,
            service=movement_service,
            delete=self._on_delete,
            reload=self.refresh,
            on_changed=on_changed,
        )

        layout: QVBoxLayout = setup_standard_rtl_dialog(
            self,
            title="הוצאות סיבוס",
            margins=(32, 24, 32, 24),
            spacing=12,
        )
        self.setMinimumWidth(880)
        self.setMinimumHeight(560)

        title = QLabel(self._account_name or "סיבוס", self)
        title.setObjectName("HeaderTitle")
        try:
            title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        except QT_ERRORS:
            pass
        layout.addWidget(title)

        self._table = QTableWidget(self)
        self._table.setObjectName("MovementsTable")
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            ["תאריך", "סכום", "קטגוריה", "סוג", "תיאור", "מחיקה"]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(38)
        self._table.setEditTriggers(QTableWidget.EditTrigger.AllEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        try:
            self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        except QT_ERRORS:
            pass
        try:
            hh = self._table.horizontalHeader()
            hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # תאריך
            hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # סכום
            hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)             # קטגוריה
            hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)             # סוג
            hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)           # תיאור
            hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)             # מחק
            hh.setStretchLastSection(False)
            self._table.setColumnWidth(2, 130)
            self._table.setColumnWidth(3, 110)
            self._table.setColumnWidth(5, 80)
        except QT_ERRORS:
            pass
        self._table.setItemDelegateForColumn(5, FullCellDelegate(self._table))
        self._editor.bind_table(self._table, description_col=4)
        layout.addWidget(self._table, 1)

        layout.addLayout(self._editor.footer())

        self.refresh()

    def done(self, result: int) -> None:
        self._editor.finish()
        super().done(result)

    def refresh(self) -> None:
        try:
            all_movements = list(self._movement_service.list_movements())
        except QT_ERRORS:
            all_movements = []

        expenses: List[BankMovement] = []
        for m in all_movements:
            try:
                if str(m.account_name) != self._account_name:
                    continue
                if counts_as_transfer(m):
                    continue
                if float(m.amount) >= 0:
                    continue
            except QT_ERRORS:
                continue
            if not self._editor.is_hidden(m):
                expenses.append(m)

        try:
            expenses.sort(key=lambda m: parse_iso_date(str(m.date)), reverse=True)
        except QT_ERRORS:
            pass

        with self._editor.loading():
            self._populate(expenses)

    def _populate(self, expenses: List[BankMovement]) -> None:
        self._table.setRowCount(len(expenses))

        type_options = [
            MovementType.MONTHLY.value,
            MovementType.YEARLY.value,
            MovementType.ONE_TIME.value,
        ]

        try:
            align = Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
        except QT_ERRORS:
            align = None

        for row, m in enumerate(expenses):
            date_item = QTableWidgetItem(format_date(m.date))
            amount_item = QTableWidgetItem(format_currency(abs(float(m.amount))))
            desc_item = QTableWidgetItem(m.description or "")

            # Store movement id for save/delete operations.
            try:
                date_item.setData(Qt.ItemDataRole.UserRole, m.id)
            except QT_ERRORS:
                pass

            # date + amount are read-only
            for it in (date_item, amount_item):
                try:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                except QT_ERRORS:
                    pass

            try:
                if align is not None:
                    date_item.setTextAlignment(align)
                    amount_item.setTextAlignment(align)
                    desc_item.setTextAlignment(align)
            except QT_ERRORS:
                pass

            # Hierarchical picker; label = full path, data = the stored name.
            cat_combo = make_category_combo(self._table, self._categories, m.category)

            type_combo = QComboBox(self._table)
            type_combo.addItems(type_options)
            current_type = str(m.type.value)
            for idx, opt in enumerate(type_options):
                if opt == current_type:
                    type_combo.setCurrentIndex(idx)
                    break

            self._table.setItem(row, 0, date_item)
            self._table.setItem(row, 1, amount_item)
            self._table.setCellWidget(row, 2, cat_combo)
            self._table.setCellWidget(row, 3, type_combo)
            self._table.setItem(row, 4, desc_item)
            self._table.setCellWidget(
                row, 5, self._editor.delete_button(m, self._table)
            )
            self._editor.bind_row(m, cat_combo, type_combo)

        try:
            self._table.resizeRowsToContents()
        except QT_ERRORS:
            pass

    def _on_delete(self, movement_id: str) -> None:
        try:
            accounts = list(self._accounts_getter() or [])
        except QT_ERRORS:
            accounts = []

        try:
            new_accounts = self._movement_service.delete_movement(
                accounts,
                movement_id=str(movement_id),
                record_history=True,
            )
            self._accounts_setter(list(new_accounts))
        except QT_ERRORS:
            return

        if self._on_changed is not None:
            try:
                self._on_changed()
            except QT_ERRORS:
                pass
