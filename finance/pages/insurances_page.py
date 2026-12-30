from __future__ import annotations

from dataclasses import replace
from typing import Callable, Dict, List, Optional

from ..models.bank_movement import BankMovement
from ..models.insurance import Insurance, common_description, summarize
from ..models.insurance_service import InsuranceService
from ..qt import (
    QColor,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
    Qt,
)
from ..styles import tone as _tone
from ..ui.insurance_dialogs import InsuranceDialog, LinkExpensesDialog
from ..utils.formatting import format_currency, format_date
from ..utils.safe import QT_ERRORS
from ..widgets.category_combo import category_label
from ..widgets.empty_state import EmptyState
from .base_page import BasePage

_RENEWAL_SOON_DAYS = 30


def renewal_text(policy: Insurance) -> str:
    days = policy.days_to_renewal()
    if days is None:
        return "—"
    if policy.archived:
        return policy.renewal_date
    if days < 0:
        return f"{policy.renewal_date} · עבר"
    if days == 0:
        return f"{policy.renewal_date} · היום"
    if days <= _RENEWAL_SOON_DAYS:
        return f"{policy.renewal_date} · בעוד {days} ימים"
    return policy.renewal_date


class InsurancesPage(BasePage):
    """The user's insurance policies, and the expenses that pay for each."""

    def __init__(self, *args, **kwargs) -> None:
        kwargs.setdefault("page_title", "ביטוחים")
        kwargs.setdefault("current_route", "insurances")
        self._service = InsuranceService()
        self._policies: List[Insurance] = []
        self._assigned: Dict[str, List[BankMovement]] = {}
        self._selected_id: str = ""
        self._summary_labels: Dict[str, QLabel] = {}
        self._table: Optional[QTableWidget] = None
        self._empty: Optional[EmptyState] = None
        self._expenses_table: Optional[QTableWidget] = None
        self._expenses_title: Optional[QLabel] = None
        self._policy_buttons: List[QToolButton] = []
        super().__init__(*args, **kwargs)

    def on_route_activated(self) -> None:
        super().on_route_activated()
        self._reload()

    # ------------------------------------------------------------------ build
    def _build_content(self, content_col: QVBoxLayout) -> None:
        self._clear_content_layout(content_col)
        self._summary_labels = {}
        self._policy_buttons = []

        root = QWidget(self)
        root.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        content_col.addWidget(root, 1)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        cards = QHBoxLayout()
        cards.setSpacing(12)
        for key, title, style in (
            ("monthly", "עלות חודשית", "MonthExpenseCard"),
            ("yearly", "עלות שנתית", "MonthNetCard"),
            ("paid", "שולם השנה", "MonthIncomeCard"),
            ("count", "ביטוחים פעילים", "MonthInfoCard"),
        ):
            card = QWidget(root)
            card.setObjectName(style)
            card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 16, 16, 16)
            cl.setSpacing(6)
            t = QLabel(title, card)
            t.setObjectName("StatTitle")
            v = QLabel("—", card)
            v.setObjectName("StatValueCard")
            cl.addWidget(t, 0, Qt.AlignmentFlag.AlignHCenter)
            cl.addWidget(v, 0, Qt.AlignmentFlag.AlignHCenter)
            cards.addWidget(card, 1)
            self._summary_labels[key] = v
        lay.addLayout(cards)

        panel, _, buttons = self._panel(root, "הביטוחים שלי")
        self._button(buttons, "הוסף", "הוסף ביטוח", self._on_add)
        for text, tip, handler in (
            ("ערוך", "ערוך ביטוח", self._on_edit),
            ("מחק", "מחק ביטוח", self._on_delete),
        ):
            self._policy_buttons.append(self._button(buttons, text, tip, handler))
        self._table = self._make_table(
            panel,
            ["שם", "סוג", "חברה", "עלות חודשית", "עלות שנתית", "חיוב אחרון", "חידוש"],
        )
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        for col in range(1, 7):  # the name takes what is left
            self._table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        self._table.doubleClicked.connect(lambda _index: self._on_edit())
        self._empty = EmptyState(
            "עדיין אין ביטוחים. הוסף ביטוח וקשר אליו את החיובים כדי לראות כמה הוא עולה.",
            "הוסף ביטוח",
            self._on_add,
            panel,
        )
        panel.layout().addWidget(self._empty, 1)
        lay.addWidget(panel, 1)

        panel, self._expenses_title, buttons = self._panel(root, "")
        for text, tip, handler in (
            ("קשר הוצאות", "קשר הוצאות לביטוח", self._on_link),
            ("הסר קישור", "הסר קישור של ההוצאות שנבחרו", self._on_unlink),
        ):
            self._policy_buttons.append(self._button(buttons, text, tip, handler))
        self._expenses_table = self._make_table(
            panel, ["תאריך", "סכום", "תיאור", "קטגוריה", "חשבון", "קישור"]
        )
        lay.addWidget(panel, 1)

        self._reload()

    @staticmethod
    def _panel(parent: QWidget, title: str) -> tuple[QWidget, QLabel, QHBoxLayout]:
        panel = QWidget(parent)
        panel.setObjectName("ContentPanel")
        panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(16, 12, 16, 16)
        lay.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel(title, panel)
        label.setObjectName("PanelTitle")
        row.addWidget(label, 1)
        lay.addLayout(row)
        return panel, label, row

    def _button(
        self, row: QHBoxLayout, text: str, tooltip: str, handler: Callable[[], None]
    ) -> QToolButton:
        btn = QToolButton(self)
        btn.setObjectName("TextActionButton")
        btn.setText(text)
        btn.setToolTip(tooltip)
        btn.clicked.connect(lambda _checked=False: handler())
        row.addWidget(btn)
        return btn

    @staticmethod
    def _make_table(panel: QWidget, headers: List[str]) -> QTableWidget:
        table = QTableWidget(panel)
        table.setObjectName("ActionHistoryTableWidget")
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        try:
            table.verticalHeader().setVisible(False)
            header = table.horizontalHeader()
            header.setObjectName("ActionHistoryHeader")
            header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        except QT_ERRORS:
            pass
        panel.layout().addWidget(table, 1)
        return table

    # ---------------------------------------------------------------- refresh
    def _reload(self) -> None:
        if self._table is None:
            return
        self._policies = self._service.list_insurances()
        self._assigned = self._service.assigned_expenses()

        s = summarize(self._policies, self._assigned)
        for key, text in (
            ("monthly", format_currency(s.monthly, use_compact=True)),
            ("yearly", format_currency(s.yearly, use_compact=True)),
            ("paid", format_currency(s.paid_this_year, use_compact=True)),
            ("count", str(s.count)),
        ):
            self._summary_labels[key].setText(text)

        self._table.setVisible(bool(self._policies))
        if self._empty is not None:
            self._empty.setVisible(not self._policies)

        ids = [p.id for p in self._policies]
        if self._selected_id not in ids:
            self._selected_id = ids[0] if ids else ""

        self._table.blockSignals(True)
        try:
            self._table.setRowCount(len(self._policies))
            for row, p in enumerate(self._policies):
                self._fill_policy_row(row, p)
            if self._selected_id:
                # Not selectRow(): Qt ignores it in a right-to-left table.
                self._table.setCurrentCell(ids.index(self._selected_id), 0)
        finally:
            self._table.blockSignals(False)
        self._refresh_expenses()

    def _fill_policy_row(self, row: int, p: Insurance) -> None:
        cost = p.cost(self._assigned.get(p.id, []))
        last = cost.last_payment
        # "~" marks an estimate from the typed premium, with no expense behind it.
        mark = "" if cost.is_actual else "~"
        texts = (
            f"{p.name} (לא פעיל)" if p.archived else p.name,
            p.kind.value,
            p.provider or "—",
            f"{mark}{format_currency(cost.monthly)}",
            f"{mark}{format_currency(cost.yearly)}",
            format_date(last.date) if last else "לא קושר",
            renewal_text(p),
        )
        days = p.days_to_renewal()
        for col, text in enumerate(texts):
            item = QTableWidgetItem(text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            tips = [f"פוליסה {p.policy_number}" if p.policy_number else "", p.notes]
            if col in (3, 4) and not cost.is_actual:
                tips = ["לפי הפרמיה שהוזנה — עדיין אין הוצאות מקושרות"]
            elif col == 5 and last is not None:
                tips = [format_currency(-last.amount)]
            item.setToolTip("\n".join(t for t in tips if t))
            if p.archived:
                item.setForeground(QColor(_tone.ink_faint()))
            elif col == 6 and days is not None and days <= _RENEWAL_SOON_DAYS:
                item.setForeground(QColor(_tone.money_neg()))
            if self._table is not None:
                self._table.setItem(row, col, item)

    def _refresh_expenses(self) -> None:
        if self._expenses_table is None or self._expenses_title is None:
            return
        policy = self._selected()
        for btn in self._policy_buttons:
            btn.setEnabled(policy is not None)
        if policy is None:
            self._expenses_table.setRowCount(0)
            self._expenses_title.setText("הוסף ביטוח כדי לקשר אליו הוצאות")
            return

        rows = list(reversed(self._assigned.get(policy.id, [])))
        total = format_currency(sum(-m.amount for m in rows))
        self._expenses_title.setText(
            f"הוצאות של {policy.name} · {len(rows)} חיובים · {total}"
            if rows
            else f"אין הוצאות מקושרות אל {policy.name} — לחץ על ״קשר הוצאות״"
        )
        picked = set(policy.linked_movement_ids)
        self._expenses_table.clearSelection()
        self._expenses_table.setRowCount(len(rows))
        for row, m in enumerate(rows):
            texts = (
                format_date(m.date),
                format_currency(-m.amount),
                str(m.description or ""),
                category_label(m.category) if m.category else "",
                str(m.account_name),
                "ידני" if m.id in picked else "אוטומטי",
            )
            for col, text in enumerate(texts):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setData(Qt.ItemDataRole.UserRole, m.id)
                self._expenses_table.setItem(row, col, item)

    def _selected(self) -> Optional[Insurance]:
        return next((p for p in self._policies if p.id == self._selected_id), None)

    def _on_selection_changed(self) -> None:
        if self._table is None:
            return
        # Not currentRow(): it can still be the old row when this signal fires.
        items = self._table.selectedItems()
        row = items[0].row() if items else -1
        if 0 <= row < len(self._policies):
            self._selected_id = self._policies[row].id
            self._refresh_expenses()

    # ---------------------------------------------------------------- actions
    def _on_add(self) -> None:
        self._edit(None)

    def _on_edit(self) -> None:
        policy = self._selected()
        if policy is not None:
            self._edit(policy)

    def _edit(self, policy: Optional[Insurance]) -> None:
        dlg = InsuranceDialog(insurance=policy, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        saved = dlg.get_insurance()
        if saved is None:
            return
        self._service.upsert_insurance(saved)
        self._selected_id = saved.id
        self._reload()

    def _on_delete(self) -> None:
        policy = self._selected()
        if policy is None:
            return
        if self._confirm(
            "מחיקה", f'למחוק את "{policy.name}"?\nההוצאות עצמן לא יימחקו.'
        ):
            self._service.delete_insurance(policy.id)
            self._reload()

    def _on_link(self) -> None:
        policy = self._selected()
        if policy is None:
            return
        names = {p.id: p.name for p in self._policies}
        dlg = LinkExpensesDialog(
            insurance=policy,
            expenses=self._service.list_expenses(),
            owner_names={
                m.id: names.get(pid, "")
                for pid, rows in self._assigned.items()
                for m in rows
            },
            linked_ids={m.id for m in self._assigned.get(policy.id, [])},
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        added = dlg.added()
        self._service.update_links(
            policy.id, link=[m.id for m in added], unlink=[m.id for m in dlg.removed()]
        )
        self._reload()
        self._offer_auto_link(added)

    def _offer_auto_link(self, added: List[BankMovement]) -> None:
        """Expenses recur: offer to link the same merchant's future charges."""
        policy = self._selected()
        text = common_description(added)
        if policy is None or policy.vendor_query or not text:
            return
        if self._confirm(
            "קישור אוטומטי",
            f'לקשר אל "{policy.name}" גם כל הוצאה אחרת, קיימת או עתידית, '
            f'שהתיאור שלה מכיל "{text}"?',
        ):
            self._service.upsert_insurance(replace(policy, vendor_query=text))
            self._reload()

    def _on_unlink(self) -> None:
        policy = self._selected()
        if policy is None or self._expenses_table is None:
            return
        ids = {
            str(item.data(Qt.ItemDataRole.UserRole))
            for item in self._expenses_table.selectedItems()
        }
        if not ids:
            QMessageBox.information(self, "הסרת קישור", "בחר הוצאות מהרשימה")
            return
        self._service.update_links(policy.id, unlink=ids)
        self._reload()

    def _confirm(self, title: str, text: str) -> bool:
        yes = QMessageBox.StandardButton.Yes
        return (
            QMessageBox.question(self, title, text, yes | QMessageBox.StandardButton.No)
            == yes
        )
