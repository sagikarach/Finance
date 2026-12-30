from __future__ import annotations

from typing import Callable, List, Optional

from ..models.accounts import parse_iso_date
from ..models.bank_movement import BankMovement, counts_as_transfer
from ..models.bank_movement_service import BankMovementService
from ..qt import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QToolButton,
    Qt,
    QVBoxLayout,
    QWidget,
)
from .dialog_utils import setup_standard_rtl_dialog
from .movement_editor import MovementEditor
from .movements_table import build_movements_table, fill_movements_table
from ..widgets.month_picker import _MONTH_NAMES
from ..utils.safe import QT_ERRORS


class MonthMovementsDialog(QDialog):
    def __init__(
        self,
        *,
        year: int,
        month: int,
        movement_service: BankMovementService,
        parent: Optional[QDialog] = None,
        on_saved: Optional[Callable[[], None]] = None,
        on_delete_movement: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._year = year
        self._month = month
        self._movement_service = movement_service
        self._on_delete_movement = on_delete_movement
        self._editor = MovementEditor(
            self,
            service=movement_service,
            delete=self._delete_movement,
            reload=self._load,
            on_changed=on_saved,
        )

        self._income_table: Optional[QTableWidget] = None
        self._expense_table: Optional[QTableWidget] = None
        self._income_container: Optional[QWidget] = None
        self._expense_container: Optional[QWidget] = None
        self._income_toggle: Optional[QPushButton] = None
        self._expense_toggle: Optional[QPushButton] = None
        self._title_label: Optional[QLabel] = None

        layout: QVBoxLayout = setup_standard_rtl_dialog(
            self,
            title="עריכת תנועות חודשיות",
            margins=(32, 24, 32, 24),
            spacing=12,
        )
        try:
            self.setMinimumSize(1100, 700)
            self.resize(1280, 780)
            self.setSizeGripEnabled(True)
        except QT_ERRORS:
            try:
                self.setMinimumWidth(1100)
                self.setMinimumHeight(700)
            except QT_ERRORS:
                pass

        # Header: ← / → arrows flanking the month title to step between months.
        is_dark = False
        try:
            from ..qt import QApplication

            app = QApplication.instance()
            if app is not None:
                is_dark = str(app.property("theme") or "light") == "dark"
        except QT_ERRORS:
            is_dark = False

        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        header_row.addStretch(1)

        # Left arrow steps to the previous (older) month, right arrow to the next
        # (newer) one. In RTL the first-added widget sits on the right, so add the
        # "next" button first to keep ← on the left and → on the right.
        self._prev_btn = QToolButton(self)
        self._prev_btn.setObjectName("IconButton")
        self._prev_btn.setToolTip("חודש קודם")
        self._next_btn = QToolButton(self)
        self._next_btn.setObjectName("IconButton")
        self._next_btn.setToolTip("חודש הבא")
        for b, icon, fallback in (
            (self._prev_btn, "arrow_left", "←"),
            (self._next_btn, "arrow_right", "→"),
        ):
            try:
                from ..utils.icons import apply_icon

                apply_icon(b, icon, size=20, is_dark=is_dark)
                if b.icon().isNull():
                    b.setText(fallback)
            except QT_ERRORS:
                b.setText(fallback)
            try:
                b.setCursor(Qt.CursorShape.PointingHandCursor)
            except QT_ERRORS:
                pass
        self._prev_btn.clicked.connect(lambda: self._shift_month(-1))
        self._next_btn.clicked.connect(lambda: self._shift_month(1))

        self._title_label = QLabel(self._month_title(year, month), self)
        self._title_label.setObjectName("HeaderTitle")
        try:
            self._title_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        except QT_ERRORS:
            pass

        header_row.addWidget(self._next_btn, 0)
        header_row.addWidget(self._title_label, 0)
        header_row.addWidget(self._prev_btn, 0)
        header_row.addStretch(1)
        layout.addLayout(header_row)

        # Tab selector (asset-page style): show the outcome OR the income table,
        # never both. The active tab merges into the panel directly below it.
        tabs_wrap = QWidget(self)
        tabs_wrap_l = QVBoxLayout(tabs_wrap)
        tabs_wrap_l.setContentsMargins(0, 0, 0, 0)
        tabs_wrap_l.setSpacing(0)

        tab_bar_w = QWidget(tabs_wrap)
        tab_bar = QHBoxLayout(tab_bar_w)
        tab_bar.setContentsMargins(0, 0, 0, 0)
        tab_bar.setSpacing(4)
        self._expense_toggle = QPushButton("הוצאות", tab_bar_w)
        self._expense_toggle.setObjectName("AssetTabButton")
        self._income_toggle = QPushButton("הכנסות", tab_bar_w)
        self._income_toggle.setObjectName("AssetTabButton")
        for btn in (self._expense_toggle, self._income_toggle):
            btn.setCheckable(True)
            try:
                btn.setMinimumHeight(34)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
            except QT_ERRORS:
                pass
        self._expense_toggle.clicked.connect(
            lambda: self._set_view(show_income=False)
        )
        self._income_toggle.clicked.connect(
            lambda: self._set_view(show_income=True)
        )
        tab_bar.addWidget(self._expense_toggle, 0)
        tab_bar.addWidget(self._income_toggle, 0)
        tab_bar.addStretch(1)
        tabs_wrap_l.addWidget(tab_bar_w, 0)

        self._expense_container = self._build_table_panel(tabs_wrap)
        self._expense_table = build_movements_table(self._expense_container, self._editor)
        self._expense_container.layout().addWidget(self._expense_table, 1)

        self._income_container = self._build_table_panel(tabs_wrap)
        self._income_table = build_movements_table(self._income_container, self._editor)
        self._income_container.layout().addWidget(self._income_table, 1)

        tabs_wrap_l.addWidget(self._expense_container, 1)
        tabs_wrap_l.addWidget(self._income_container, 1)
        layout.addWidget(tabs_wrap, 1)

        layout.addLayout(self._editor.footer(), 0)

        self._load()
        # Default to the outcome (expenses) table.
        self._set_view(show_income=False)

    @staticmethod
    def _month_title(year: int, month: int) -> str:
        return f"{_MONTH_NAMES[int(month) - 1]} {int(year)}"

    def done(self, result: int) -> None:
        self._editor.finish()
        super().done(result)

    def _shift_month(self, delta: int) -> None:
        self._editor.commit_open_edit()
        m = self._month + int(delta)
        y = self._year
        while m < 1:
            m += 12
            y -= 1
        while m > 12:
            m -= 12
            y += 1
        self._year, self._month = y, m
        if self._title_label is not None:
            self._title_label.setText(self._month_title(y, m))
        self._load()

    def _build_table_panel(self, parent: QWidget) -> QWidget:
        panel = QWidget(parent)
        panel.setObjectName("AssetTablePanel")
        try:
            panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        except QT_ERRORS:
            pass
        col = QVBoxLayout(panel)
        col.setContentsMargins(12, 12, 12, 12)
        col.setSpacing(8)
        return panel

    def _set_view(self, *, show_income: bool) -> None:
        if self._income_container is not None:
            self._income_container.setVisible(show_income)
        if self._expense_container is not None:
            self._expense_container.setVisible(not show_income)
        if self._income_toggle is not None:
            self._income_toggle.setChecked(show_income)
        if self._expense_toggle is not None:
            self._expense_toggle.setChecked(not show_income)

    def _list_categories(self, is_income: bool) -> List[str]:
        try:
            return self._movement_service.list_categories(is_income)
        except QT_ERRORS:
            return []

    def _load(self) -> None:
        try:
            all_movements = list(self._movement_service.list_movements())
        except QT_ERRORS:
            all_movements = []

        in_month: List[BankMovement] = []
        for m in all_movements:
            try:
                dt = parse_iso_date(m.date)
                if dt.year == self._year and dt.month == self._month:
                    in_month.append(m)
            except QT_ERRORS:
                continue

        in_month.sort(key=lambda m: parse_iso_date(m.date), reverse=True)

        # transfers aren't income/expense — exclude them so this editor matches
        # the monthly report (which also ignores them)
        regular = [
            m
            for m in in_month
            if not counts_as_transfer(m) and not self._editor.is_hidden(m)
        ]
        incomes = [m for m in regular if float(m.amount) > 0]
        expenses = [m for m in regular if float(m.amount) <= 0]

        for table, movements in (
            (self._income_table, incomes),
            (self._expense_table, expenses),
        ):
            if table is not None:
                fill_movements_table(
                    table,
                    movements,
                    editor=self._editor,
                    list_categories=self._list_categories,
                )

    def _delete_movement(self, movement_id: str) -> None:
        if self._on_delete_movement is not None:
            self._on_delete_movement(movement_id)
