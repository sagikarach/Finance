from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Optional, Set

from ..models.accounts import parse_iso_date
from ..models.bank_movement import BankMovement, MovementType
from ..models.insurance import Insurance, InsuranceKind, PremiumFrequency
from ..models.movement_matching import normalize_text
from ..qt import (
    QCheckBox,
    QComboBox,
    QDate,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    Qt,
    QWidget,
)
from ..styles import tone as _tone
from ..utils.formatting import format_currency, format_date, parse_float
from ..utils.safe import QT_ERRORS
from ..widgets.category_combo import category_label
from .dialog_utils import (
    create_standard_buttons_row,
    setup_calendar_popup,
    setup_standard_rtl_dialog,
)


class InsuranceDialog(QDialog):
    """Create / edit a policy. Linked expenses are managed separately."""

    def __init__(
        self, *, insurance: Optional[Insurance] = None, parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self._insurance = insurance
        root = setup_standard_rtl_dialog(self, "ביטוח", spacing=8)
        self.setMinimumWidth(420)

        title = QLabel("ביטוח חדש" if insurance is None else "עריכת ביטוח", self)
        title.setObjectName("HeaderTitle")
        root.addWidget(title)

        def add_field(label: str, *widgets: QWidget) -> None:
            root.addWidget(QLabel(label, self))
            row = QHBoxLayout()
            row.setSpacing(8)
            for w in widgets:
                row.addWidget(w, 1)
            root.addLayout(row)

        self._name = QLineEdit(self)
        self._name.setPlaceholderText("לדוגמה: ביטוח מקיף לרכב")
        self._kind = QComboBox(self)
        self._kind.addItems([k.value for k in InsuranceKind])
        add_field("שם וסוג", self._name, self._kind)

        self._provider = QLineEdit(self)
        self._provider.setPlaceholderText("חברת הביטוח")
        self._policy_number = QLineEdit(self)
        self._policy_number.setPlaceholderText("מספר פוליסה (לא חובה)")
        add_field("חברה ומספר פוליסה", self._provider, self._policy_number)

        self._premium = QLineEdit(self)
        self._premium.setPlaceholderText("סכום (₪)")
        self._frequency = QComboBox(self)
        self._frequency.addItems([f.value for f in PremiumFrequency])
        add_field("פרמיה צפויה", self._premium, self._frequency)

        self._has_renewal = QCheckBox("יש תאריך חידוש", self)
        self._renewal = QDateEdit(self)
        self._renewal.setCalendarPopup(True)
        setup_calendar_popup(self._renewal)
        self._renewal.setDisplayFormat("yyyy-MM-dd")
        self._renewal.setDate(QDate.currentDate().addYears(1))
        self._renewal.setEnabled(False)
        self._has_renewal.toggled.connect(self._renewal.setEnabled)
        add_field("חידוש", self._has_renewal, self._renewal)

        self._query = QLineEdit(self)
        self._query.setPlaceholderText("טקסט מתיאור החיוב (לא חובה)")
        self._query.setToolTip(
            "כל הוצאה שהתיאור שלה מכיל את הטקסט תקושר לביטוח — גם חיובים עתידיים"
        )
        add_field("קישור אוטומטי של הוצאות לפי טקסט", self._query)

        self._notes = QLineEdit(self)
        add_field("הערות", self._notes)

        self._archived = QCheckBox("הביטוח כבר לא פעיל", self)
        root.addWidget(self._archived)

        buttons, save_btn, cancel_btn = create_standard_buttons_row(self, "שמור")
        root.addLayout(buttons)
        save_btn.clicked.connect(self._on_save)
        cancel_btn.clicked.connect(self.reject)

        if insurance is None:
            self._archived.setVisible(False)
        else:
            self._load(insurance)

    def _load(self, p: Insurance) -> None:
        self._name.setText(p.name)
        self._kind.setCurrentText(p.kind.value)
        self._provider.setText(p.provider)
        self._policy_number.setText(p.policy_number)
        if p.premium:
            self._premium.setText(f"{p.premium:.2f}".rstrip("0").rstrip("."))
        self._frequency.setCurrentText(p.frequency.value)
        if p.days_to_renewal() is not None:
            d = parse_iso_date(p.renewal_date)
            self._renewal.setDate(QDate(d.year, d.month, d.day))
            self._has_renewal.setChecked(True)
        self._query.setText(p.vendor_query)
        self._notes.setText(p.notes)
        self._archived.setChecked(p.archived)

    def _on_save(self) -> None:
        name = self._name.text().strip()
        if not name:
            QMessageBox.warning(self, "שגיאה", "יש להזין שם לביטוח")
            return
        premium_text = self._premium.text().strip()
        premium = parse_float(premium_text) if premium_text else 0.0
        if premium is None or not 0 <= premium < float("inf"):
            QMessageBox.warning(self, "שגיאה", "יש להזין סכום פרמיה תקין")
            return
        self._insurance = replace(
            self._insurance or Insurance(),
            name=name,
            kind=InsuranceKind(self._kind.currentText()),
            provider=self._provider.text().strip(),
            policy_number=self._policy_number.text().strip(),
            premium=premium,
            frequency=PremiumFrequency(self._frequency.currentText()),
            renewal_date=self._renewal.date().toString("yyyy-MM-dd")
            if self._has_renewal.isChecked()
            else "",
            vendor_query=self._query.text().strip(),
            notes=self._notes.text().strip(),
            archived=self._archived.isChecked(),
        )
        self.accept()

    def get_insurance(self) -> Optional[Insurance]:
        return self._insurance


class LinkExpensesDialog(QDialog):
    """Tick the expenses that pay for a policy. Expenses of other policies are
    labelled; ticking one moves it here."""

    _HEADERS = ["", "תאריך", "סכום", "תיאור", "קטגוריה", "סוג", "מקושר אל"]

    def __init__(
        self,
        *,
        insurance: Insurance,
        expenses: List[BankMovement],
        owner_names: Dict[str, str],
        linked_ids: Set[str],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._expenses = expenses
        self._initial = set(linked_ids)
        root = setup_standard_rtl_dialog(self, "קישור הוצאות")
        self.resize(860, 560)

        title = QLabel(f"הוצאות של {insurance.name}", self)
        title.setObjectName("HeaderTitle")
        root.addWidget(title)

        filters = QHBoxLayout()
        self._search = QLineEdit(self)
        self._search.setPlaceholderText("חיפוש לפי תיאור, קטגוריה או סכום")
        self._monthly_only = QCheckBox("רק הוצאות חודשיות", self)
        filters.addWidget(self._search, 1)
        filters.addWidget(self._monthly_only)
        root.addLayout(filters)

        self._table = QTableWidget(self)
        self._table.setObjectName("ActionHistoryTableWidget")
        # The native empty box is invisible on the dark theme's background.
        self._table.setStyleSheet(
            "QTableWidget::indicator:unchecked{width:14px;height:14px;"
            "border:1px solid %s;border-radius:3px;}" % _tone.ink_soft()
        )
        self._table.setColumnCount(len(self._HEADERS))
        self._table.setHorizontalHeaderLabels(self._HEADERS)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        try:
            self._table.verticalHeader().setVisible(False)
            header = self._table.horizontalHeader()
            header.setObjectName("ActionHistoryHeader")
            header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        except QT_ERRORS:
            pass
        root.addWidget(self._table, 1)

        self._haystacks: List[str] = []
        self._table.setRowCount(len(expenses))
        for row, m in enumerate(expenses):
            category = category_label(m.category) if m.category else ""
            check = QTableWidgetItem("")
            check.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            check.setCheckState(
                Qt.CheckState.Checked if m.id in self._initial else Qt.CheckState.Unchecked
            )
            self._table.setItem(row, 0, check)
            texts = (
                format_date(m.date),
                format_currency(-m.amount),
                str(m.description or ""),
                category,
                str(m.type.value),
                owner_names.get(m.id, ""),
            )
            for col, text in enumerate(texts, start=1):
                self._table.setItem(row, col, QTableWidgetItem(text))
            self._haystacks.append(
                normalize_text(
                    f"{m.description or ''} {category} {-m.amount:.2f} {-m.amount:,.2f}"
                ).casefold()
            )

        self._summary = QLabel("", self)
        self._summary.setObjectName("Subtitle")
        root.addWidget(self._summary)

        buttons, save_btn, cancel_btn = create_standard_buttons_row(self, "שמור קישורים")
        # Enter in the search box must not close the dialog.
        save_btn.setDefault(False)
        save_btn.setAutoDefault(False)
        cancel_btn.setAutoDefault(False)
        root.addLayout(buttons)
        save_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)

        self._search.textChanged.connect(self._apply_filter)
        self._monthly_only.toggled.connect(self._apply_filter)
        self._table.itemChanged.connect(lambda _item: self._update_summary())
        self._update_summary()

    def _apply_filter(self, *_args) -> None:
        words = normalize_text(self._search.text()).casefold().split()
        monthly_only = self._monthly_only.isChecked()
        for row, m in enumerate(self._expenses):
            hidden = (monthly_only and m.type != MovementType.MONTHLY) or not all(
                w in self._haystacks[row] for w in words
            )
            self._table.setRowHidden(row, hidden)

    def _checked(self) -> List[BankMovement]:
        return [
            m
            for row, m in enumerate(self._expenses)
            if self._table.item(row, 0).checkState() == Qt.CheckState.Checked
        ]

    def _update_summary(self) -> None:
        rows = self._checked()
        total = sum(-m.amount for m in rows)
        self._summary.setText(f"נבחרו {len(rows)} הוצאות · {format_currency(total)}")

    def added(self) -> List[BankMovement]:
        return [m for m in self._checked() if m.id not in self._initial]

    def removed(self) -> List[BankMovement]:
        checked = {m.id for m in self._checked()}
        return [
            m for m in self._expenses if m.id in self._initial and m.id not in checked
        ]
