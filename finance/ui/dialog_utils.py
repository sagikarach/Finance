from __future__ import annotations

from ..qt import QDialog, QVBoxLayout, QHBoxLayout, QPushButton, Qt, QComboBox, QWidget, QStyledItemDelegate
from ..utils.formatting import format_date
from ..utils.safe import QT_ERRORS
from ..utils.rtl import unwrap_rtl as unwrap_rtl, wrap_hebrew_rtl as wrap_hebrew_rtl

try:
    from PySide6.QtWidgets import QCalendarWidget as _BaseCalendar
    from PySide6.QtCore import QDate
    from PySide6.QtGui import QColor, QPainter

    class _LTRCalendarWidget(_BaseCalendar):
        """
        QCalendarWidget replacement that draws all cell text with explicit
        colors, bypassing Qt's palette / RTL-direction rendering that makes
        double-digit day numbers invisible inside RTL parent dialogs.
        """

        def paintCell(self, painter: QPainter, rect, date: QDate) -> None:  # type: ignore[override]
            try:
                align = Qt.AlignmentFlag.AlignCenter
            except AttributeError:
                align = Qt.AlignCenter  # type: ignore[attr-defined]

            today = QDate.currentDate()
            selected = self.selectedDate()
            is_current = (date.month() == self.monthShown()
                          and date.year() == self.yearShown())
            is_weekend = date.dayOfWeek() >= 6  # Saturday=6, Sunday=7

            if date == selected:
                bg = QColor("#2563eb")
                fg = QColor("#ffffff")
            elif date == today:
                bg = QColor("#bfdbfe")
                fg = QColor("#1d4ed8")
            elif not is_current:
                bg = QColor("#e5f0ff")
                fg = QColor("#94a3b8")
            elif is_weekend:
                bg = QColor("#e5f0ff")
                fg = QColor("#ef4444")
            else:
                bg = QColor("#e5f0ff")
                fg = QColor("#0f172a")

            painter.save()
            painter.fillRect(rect, bg)
            painter.setPen(fg)
            font = painter.font()
            font.setPointSize(11)
            painter.setFont(font)
            painter.drawText(rect, align, str(date.day()))
            painter.restore()

except QT_ERRORS:
    _LTRCalendarWidget = None  # type: ignore[assignment,misc]


class FullCellDelegate(QStyledItemDelegate):
    def updateEditorGeometry(self, editor, option, index):  # type: ignore[override]
        r = option.rect
        editor.setFixedWidth(r.width())
        editor.setGeometry(r)


def setup_standard_rtl_dialog(
    dialog: QDialog,
    title: str | None = None,
    margins: tuple[int, int, int, int] = (24, 24, 24, 24),
    spacing: int = 12,
) -> QVBoxLayout:
    if title:
        dialog.setWindowTitle(title)

    dialog.setModal(True)

    try:
        dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    except QT_ERRORS:
        pass

    try:
        dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    except QT_ERRORS:
        try:
            dialog.setLayoutDirection(Qt.RightToLeft)
        except QT_ERRORS:
            pass

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def create_standard_buttons_row(
    parent: QDialog,
    primary_text: str,
    cancel_text: str = "ביטול",
) -> tuple[QHBoxLayout, QPushButton, QPushButton]:
    buttons_row = QHBoxLayout()
    buttons_row.setSpacing(12)

    cancel_btn = QPushButton(cancel_text, parent)
    cancel_btn.setObjectName("SecondaryButton")
    primary_btn = QPushButton(primary_text, parent)

    try:
        primary_btn.setDefault(True)
    except QT_ERRORS:
        pass

    buttons_row.addWidget(cancel_btn)
    buttons_row.addStretch(1)
    buttons_row.addWidget(primary_btn)

    return buttons_row, primary_btn, cancel_btn


def setup_calendar_popup(date_edit: "QWidget") -> None:
    try:
        ltr = Qt.LayoutDirection.LeftToRight
    except AttributeError:
        ltr = Qt.LeftToRight  # type: ignore[attr-defined]

    try:
        from PySide6.QtWidgets import QWidget as _QWidget
    except QT_ERRORS:
        _QWidget = QWidget  # type: ignore[assignment]

    if _LTRCalendarWidget is not None:
        try:
            custom_cal = _LTRCalendarWidget()
            custom_cal.setLayoutDirection(ltr)
            date_edit.setCalendarWidget(custom_cal)  # type: ignore[attr-defined]
        except QT_ERRORS:
            pass
    try:
        date_edit.setLayoutDirection(ltr)
        for child in date_edit.findChildren(_QWidget):
            try:
                child.setLayoutDirection(ltr)
            except QT_ERRORS:
                pass
    except QT_ERRORS:
        pass

    try:
        cal = date_edit.calendarWidget()  # type: ignore[attr-defined]
        if cal is None:
            return
        try:
            from PySide6.QtWidgets import QCalendarWidget as _QCal
            cal.setVerticalHeaderFormat(_QCal.VerticalHeaderFormat.NoVerticalHeader)
        except QT_ERRORS:
            try:
                cal.setVerticalHeaderFormat(0)  # 0 = NoVerticalHeader
            except QT_ERRORS:
                pass

        try:
            cal.setMinimumSize(280, 220)
        except QT_ERRORS:
            pass
    except QT_ERRORS:
        pass


def make_table_danger_button(text: str, parent: QWidget) -> QPushButton:
    """
    Create a red delete button for use as a QTableWidget cell widget.

    Pair with ``FullCellDelegate`` on the column so that Qt's
    ``updateEditorGeometry`` passes the full cell rect (not the padded text
    rect).  Do NOT call ``setFixedWidth`` here — the delegate already gives
    the button exactly the column width and any hard size constraint would
    cause the button to overflow the cell by 1 px.
    """
    btn = QPushButton(text, parent)
    btn.setObjectName("DangerButton")
    # In a dialog, Enter clicks the first auto-default button — never a delete.
    btn.setAutoDefault(False)
    btn.setStyleSheet("""
        QPushButton#DangerButton {
            background: #fee2e2;
            border: 1px solid #fca5a5;
            font-weight: 700;
            color: #b91c1c;
            padding: 4px 8px;
            border-radius: 6px;
        }
        QPushButton#DangerButton:hover {
            background: #fecaca;
            border: 1px solid #f87171;
        }
        QPushButton#DangerButton:pressed {
            background: #fca5a5;
        }
    """)
    return btn


def apply_rtl_alignment(combo: QComboBox) -> None:
    try:
        model = combo.model()
    except QT_ERRORS:
        return

    try:
        align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    except QT_ERRORS:
        try:
            align = Qt.AlignRight
        except QT_ERRORS:
            return

    try:
        role = Qt.ItemDataRole.TextAlignmentRole
    except QT_ERRORS:
        try:
            role = Qt.TextAlignmentRole
        except QT_ERRORS:
            return

    try:
        row_count = model.rowCount()
    except QT_ERRORS:
        return

    for row in range(row_count):
        try:
            index = model.index(row, 0)
            model.setData(index, align, role)
        except QT_ERRORS:
            continue


def expectation_marker(m) -> str:
    """Short suffix for a movement's date cell: marked expected / plan-linked."""
    parts = []
    if bool(getattr(m, "expected", False)):
        parts.append("צפויה")
    if getattr(m, "plan_id", None):
        parts.append("הוראת קבע")
    return f" · {' · '.join(parts)}" if parts else ""


DETAILS_TIP = "לחיצה כפולה: פרטי ההוצאה — סימון כהוצאה צפויה או שיוך להוראת קבע"


def open_details_from_table(table, row: int, col: int, parent) -> None:
    """Double-click on a read-only cell (date / account / amount) of a
    movements table opens the expense details; the row's marker is updated."""
    if col not in (0, 1, 2):
        return
    item = table.item(row, 0)
    mid = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
    if not isinstance(mid, str) or not mid:
        return
    from .expense_details_dialog import open_expense_details

    if open_expense_details(mid, parent=parent):
        from ..data.bank_movement_provider import JsonFileBankMovementProvider

        m = next((x for x in JsonFileBankMovementProvider().list_movements() if x.id == mid), None)
        if m is not None and item is not None:
            item.setText(f"{format_date(m.date)}{expectation_marker(m)}")
