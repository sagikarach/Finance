"""All movements in one place: search, filter, and edit in the table itself."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from ..data.provider import AccountsProvider
from ..models.accounts import parse_iso_date
from ..models.bank_movement import BankMovement, MovementKind
from ..models.category_tree import active_tree
from ..models.movement_filters import MovementQuery, is_unclassified, search_movements
from ..qt import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    Qt,
    QTableWidget,
    QTimer,
    QVBoxLayout,
    QWidget,
)
from ..ui.movement_editor import MovementEditor
from ..ui.movements_table import (
    build_movements_table,
    fill_movements_table,
    limit_category_column,
)
from ..utils.formatting import format_currency
from ..utils.safe import PARSE_ERRORS
from ..widgets.category_combo import category_label
from ..widgets.empty_state import EmptyState
from ..widgets.month_picker import _MONTH_NAMES
from .base_page import BasePage

# Every row holds live pickers, which are slow to build: show a page at a time.
PAGE_ROWS = 100
_SEARCH_DELAY_MS = 250


class MovementsPage(BasePage):
    def __init__(
        self,
        app_context: Optional[Dict[str, str]] = None,
        parent: Optional[QWidget] = None,
        provider: Optional[AccountsProvider] = None,
        navigate: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._query = MovementQuery()
        self._limit = PAGE_ROWS
        self._filter_values: Dict[QComboBox, List[Any]] = {}
        self._active = False  # nothing is loaded before the page is first shown
        self._editor: Optional[MovementEditor] = None
        super().__init__(
            app_context=app_context,
            parent=parent,
            provider=provider,
            navigate=navigate,
            page_title="תנועות",
            current_route="movements",
        )

    # ── building ──
    def _build_content(self, main_col: QVBoxLayout) -> None:
        self._clear_content_layout(main_col)
        host = QWidget(self)
        host.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        main_col.addWidget(host, 1)
        col = QVBoxLayout(host)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(12)

        self._editor = MovementEditor(
            host,
            service=self._bank_movement_service,
            delete=self._delete_movement,
            reload=self._reload,
            on_changed=None,
            on_saved=self._refresh_unclassified_count,
        )

        self._search = QLineEdit(host)
        self._search.setPlaceholderText("חיפוש לפי תיאור, קטגוריה, חשבון או סכום")
        self._search.setClearButtonEnabled(True)
        self._search.setMinimumHeight(38)
        self._search.setText(self._query.text)
        self._search_timer = QTimer(host)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(_SEARCH_DELAY_MS)
        self._search_timer.timeout.connect(self._apply_filters)
        self._search.textChanged.connect(lambda _t: self._search_timer.start())
        self._search.returnPressed.connect(self._apply_filters)
        col.addWidget(self._search)

        self._filter_values.clear()  # the old pickers are gone
        self._month = QComboBox(host)
        self._account = QComboBox(host)
        self._category = QComboBox(host)
        self._kind = QComboBox(host)
        filters = QHBoxLayout()
        filters.setSpacing(10)
        for combo in (self._month, self._kind, self._category, self._account):
            combo.setMinimumHeight(36)
            combo.setMaxVisibleItems(20)
            combo.activated.connect(lambda _i: self._apply_filters())
            filters.addWidget(combo, 1)
        self._unclassified = QPushButton("טרם סווג", host)
        self._unclassified.setObjectName("SecondaryButton")
        self._unclassified.setCheckable(True)
        self._unclassified.setChecked(self._query.unclassified)
        self._unclassified.setToolTip("רק תנועות שעדיין אין להן קטגוריה")
        self._unclassified.clicked.connect(lambda _c=False: self._apply_filters())
        filters.addWidget(self._unclassified)
        self._clear_btn = QPushButton("נקה סינון", host)
        self._clear_btn.setObjectName("SecondaryButton")
        self._clear_btn.clicked.connect(lambda _c=False: self._clear_filters())
        filters.addWidget(self._clear_btn)
        col.addLayout(filters)

        self._summary = QLabel(host)
        self._summary.setObjectName("Subtitle")
        col.addWidget(self._summary)

        panel = QWidget(host)
        panel.setObjectName("ContentPanel")
        panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        panel_col = QVBoxLayout(panel)
        panel_col.setContentsMargins(12, 12, 12, 12)
        self._table: QTableWidget = build_movements_table(panel, self._editor)
        panel_col.addWidget(self._table)

        self._body = QStackedWidget(host)
        self._no_match = EmptyState(
            "אין תנועות שמתאימות לחיפוש", "נקה סינון", self._clear_filters, host
        )
        self._no_data = EmptyState(
            "עדיין אין תנועות. אפשר להתחיל מהוספת ההוצאה הראשונה.",
            "הוספת הוצאה",
            self._on_add_outcome,
            host,
        )
        for widget in (panel, self._no_match, self._no_data):
            self._body.addWidget(widget)
        self._table_panel = panel
        col.addWidget(self._body, 1)

        footer = self._editor.footer()
        self._more_btn = QPushButton(host)
        self._more_btn.setObjectName("SecondaryButton")
        self._more_btn.clicked.connect(lambda _c=False: self._show_more())
        footer.addWidget(self._more_btn)
        col.addLayout(footer)

        if self._active:
            self._refresh_all()

    # ── filters ──
    def _fill_filters(self, movements: List[BankMovement]) -> None:
        """Offer the values that are in use; keep what is chosen now."""
        months = set()
        for m in movements:
            try:
                d = parse_iso_date(m.date)
                months.add((d.year, d.month))
            except PARSE_ERRORS:
                continue
        tree = active_tree()
        names: Set[str] = set()
        for m in movements:
            name = str(m.category or "").strip()
            parent = tree.parent_of(name) if name else None
            names.update(x for x in (name, parent.name if parent else "") if x)

        q = self._query
        month_items: List[Tuple[str, Any]] = [
            (f"{_MONTH_NAMES[month - 1]} {year}", (year, month))
            for year, month in sorted(months | ({q.month} if q.month else set()), reverse=True)
        ]
        category_items: List[Tuple[str, Any]] = sorted(
            (category_label(n, tree), n)
            for n in names | ({q.category} if q.category else set())
        )
        accounts = {str(m.account_name) for m in movements}
        account_items: List[Tuple[str, Any]] = [
            (a, a) for a in sorted(accounts | ({q.account} if q.account else set()))
        ]
        kind_items: List[Tuple[str, Any]] = [
            ("הוצאות", MovementKind.EXPENSE),
            ("הכנסות", MovementKind.INCOME),
            ("העברות", MovementKind.TRANSFER),
        ]
        for combo, everything, items, chosen in (
            (self._month, "כל החודשים", month_items, q.month),
            (self._kind, "כל התנועות", kind_items, q.kind),
            (self._category, "כל הקטגוריות", category_items, q.category),
            (self._account, "כל החשבונות", account_items, q.account),
        ):
            combo.clear()
            # Plain Python values are kept in a list: Qt may convert item data.
            values = [None] + [value for _label, value in items]
            combo.addItems([everything] + [label for label, _value in items])
            self._filter_values[combo] = values
            combo.setCurrentIndex(values.index(chosen) if chosen in values else 0)

    def _chosen(self, combo: QComboBox) -> Any:
        values = self._filter_values.get(combo, [None])
        index = combo.currentIndex()
        return values[index] if 0 <= index < len(values) else None

    def _apply_filters(self) -> None:
        self._search_timer.stop()
        query = MovementQuery(
            text=self._search.text().strip(),
            month=self._chosen(self._month),
            account=self._chosen(self._account) or "",
            category=self._chosen(self._category) or "",
            kind=self._chosen(self._kind),
            unclassified=self._unclassified.isChecked(),
        )
        if query == self._query:
            return
        self._show(query)

    def _clear_filters(self) -> None:
        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        self._search_timer.stop()
        for combo in (self._month, self._kind, self._category, self._account):
            combo.setCurrentIndex(0)
        self._unclassified.setChecked(False)
        self._show(MovementQuery())

    def _show(self, query: MovementQuery) -> None:
        if self._editor is not None:
            self._editor.commit_open_edit()
        self._query = query
        self._limit = PAGE_ROWS
        self._reload()
        self._table.scrollToTop()

    def _show_more(self) -> None:
        if self._editor is not None:
            self._editor.commit_open_edit()
        self._limit += PAGE_ROWS
        self._reload()

    # ── showing ──
    def _refresh_all(self) -> None:
        self._fill_filters(self._bank_movement_service.list_movements())
        self._reload()

    def _reload(self) -> None:
        editor = self._editor
        if editor is None:
            return
        everything = [
            m for m in self._bank_movement_service.list_movements() if not editor.is_hidden(m)
        ]
        tree = active_tree()
        found = search_movements(everything, self._query, tree)
        fill_movements_table(
            self._table,
            found[: self._limit],
            editor=editor,
            list_categories=self._bank_movement_service.list_categories,
            mark_income=True,
        )
        limit_category_column(self._table)

        income = sum(m.amount for m in found if m.kind == MovementKind.INCOME)
        spent = -sum(m.amount for m in found if m.kind == MovementKind.EXPENSE)
        count = "תנועה אחת" if len(found) == 1 else f"{len(found):,} תנועות"
        self._summary.setText(
            f"{count}  ·  הכנסות {format_currency(income)}  ·  הוצאות {format_currency(spent)}"
        )
        self._summary.setVisible(bool(found))
        self._clear_btn.setVisible(self._query != MovementQuery())
        left = len(found) - self._limit
        self._more_btn.setVisible(left > 0)
        self._more_btn.setText(f"הצג עוד {min(left, PAGE_ROWS)} (נותרו {left:,})")
        self._body.setCurrentWidget(
            self._table_panel if found else self._no_match if everything else self._no_data
        )
        self._set_unclassified_count(sum(is_unclassified(m, tree) for m in everything))

    def _refresh_unclassified_count(self) -> None:
        """After an edit. The rows stay as they are, also when one no longer
        fits the filter: a row must not vanish while it is being edited."""
        tree = active_tree()
        self._set_unclassified_count(
            sum(is_unclassified(m, tree) for m in self._bank_movement_service.list_movements())
        )

    def _set_unclassified_count(self, count: int) -> None:
        self._unclassified.setText(f"טרם סווג ({count:,})" if count else "טרם סווג")
        # Never lock the user inside the filter once everything is classified.
        self._unclassified.setEnabled(count > 0 or self._unclassified.isChecked())

    # ── page life ──
    def resizeEvent(self, event: Any) -> None:  # noqa: N802 (Qt naming)
        super().resizeEvent(event)
        # After the layout has given the table its new width.
        QTimer.singleShot(0, self, lambda: limit_category_column(self._table))

    def _finish_edits(self) -> None:
        if self._editor is not None:
            self._editor.finish()

    def on_route_activated(self) -> None:
        if self._editor is not None:
            self._editor.commit_open_edit()
        super().on_route_activated()
        self._active = True
        self._load_and_refresh_accounts()
        self._refresh_all()

    def on_route_deactivated(self) -> None:
        self._finish_edits()

    def _on_sync_clicked(self) -> None:
        self._finish_edits()  # so that the sync carries them
        super()._on_sync_clicked()

    def _open_bank_movement_dialog(self, is_income: bool) -> None:
        self._finish_edits()  # adding rebuilds the page
        super()._open_bank_movement_dialog(is_income)

    def _on_theme_changed(self, is_dark: bool) -> None:
        super()._on_theme_changed(is_dark)
        self._finish_edits()
        if isinstance(self._content_col, QVBoxLayout):
            self._build_content(self._content_col)
