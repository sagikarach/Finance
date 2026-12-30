"""Shared editing behaviour of the movements page and windows (month / account /
Sibus):

* every edit is saved the moment it is made — there is no "save" to forget;
* a delete only hides the row at first. The movement is really deleted when the
  undo offer runs out, when another one is deleted, or when the window or page closes,
  so an undone delete never reached the file or the cloud.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from typing import Any, Callable, Iterator, List, Optional

from ..models.bank_movement import BankMovement, MovementType
from ..models.bank_movement_service import BankMovementService
from ..qt import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QObject,
    QPushButton,
    Qt,
    QTableWidget,
    QTimer,
    QWidget,
)
from ..utils.formatting import format_currency
from ..utils.safe import QT_ERRORS
from ..widgets.category_combo import category_value
from .dialog_utils import make_table_danger_button, unwrap_rtl

UNDO_MS = 7000
_AUTOSAVE_TEXT = "כל שינוי נשמר מיד"


class _IgnoreWheel(QObject):
    """Scrolling over a combo in a table must scroll the table, not change the
    (instantly saved) value under the cursor."""

    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802 (Qt naming)
        if event.type() == event.Type.Wheel:
            event.ignore()  # unaccepted → Qt hands it to the table
            return True
        return False


class MovementEditor:
    def __init__(
        self,
        host: QWidget,
        *,
        service: BankMovementService,
        delete: Callable[[str], None],
        reload: Callable[[], None],
        on_changed: Optional[Callable[[], None]],
        on_saved: Optional[Callable[[], None]] = None,
    ) -> None:
        """``host`` is the window or page part that shows the table.
        ``on_saved`` runs after every stored edit, ``on_changed`` once at the end."""
        self._host = host
        self._service = service
        self._delete = delete
        self._reload = reload
        self._on_changed = on_changed
        self._on_saved = on_saved
        self._tables: List[QTableWidget] = []
        self._pending = ""  # id of the hidden, not yet deleted movement
        self._dirty = False
        self._loading = False
        self._no_wheel = _IgnoreWheel(host)
        self._timer = QTimer(host)
        self._timer.setSingleShot(True)
        self._timer.setInterval(UNDO_MS)
        self._timer.timeout.connect(self.commit_delete)

        self._status = QLabel(_AUTOSAVE_TEXT, host)
        self._status.setObjectName("Subtitle")
        self.undo_btn = QPushButton("בטל מחיקה", host)
        self.undo_btn.setObjectName("SecondaryButton")
        self.undo_btn.setAutoDefault(False)
        self.undo_btn.clicked.connect(lambda _c=False: self.undo())
        self.undo_btn.hide()

    # ── building ──
    def footer(self) -> QHBoxLayout:
        """Bottom row: save status / undo offer, and a window's close button."""
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self._status)
        row.addWidget(self.undo_btn)
        row.addStretch(1)
        host = self._host
        if not isinstance(host, QDialog):
            return row
        close_btn = QPushButton("סגור", host)
        # Enter finishes a description edit; it must not also close the window.
        close_btn.setAutoDefault(False)
        close_btn.clicked.connect(lambda _c=False: host.accept())
        row.addWidget(close_btn)
        return row

    def bind_table(self, table: QTableWidget, *, description_col: int) -> None:
        def changed(item: Any) -> None:
            if self._loading or item.column() != description_col:
                return
            id_item = table.item(item.row(), 0)
            mid = id_item.data(Qt.ItemDataRole.UserRole) if id_item is not None else None
            if isinstance(mid, str) and mid:
                self._save(mid, description=unwrap_rtl(item.text() or "").strip() or None)

        table.itemChanged.connect(changed)
        self._tables.append(table)

    def bind_row(
        self, movement: BankMovement, category: QComboBox, kind: QComboBox
    ) -> None:
        """Save the row's pickers as soon as the user chooses a value."""
        mid = str(movement.id)

        def category_chosen(_index: int) -> None:
            name = category_value(category)
            if name:
                self._save(mid, category=name)

        def type_chosen(_index: int) -> None:
            self._save(mid, type=MovementType(kind.currentText().strip()))

        category.activated.connect(category_chosen)
        kind.activated.connect(type_chosen)
        for combo in (category, kind):
            combo.installEventFilter(self._no_wheel)

    def delete_button(self, movement: BankMovement, parent: QTableWidget) -> QPushButton:
        btn = make_table_danger_button("מחק", parent)
        btn.clicked.connect(lambda _c=False: self.request_delete(movement))
        return btn

    @contextmanager
    def loading(self) -> Iterator[None]:
        """While the table is being filled, cell changes are not user edits."""
        self._loading = True
        try:
            yield
        finally:
            self._loading = False

    # ── edits ──
    def _save(self, movement_id: str, **fields: Any) -> None:
        movements = self._service.list_movements()
        index = next((i for i, m in enumerate(movements) if str(m.id) == movement_id), -1)
        if index < 0:
            return
        old = movements[index]
        if all((getattr(old, k) or None) == (v or None) for k, v in fields.items()):
            return
        movements[index] = replace(old, **fields)
        try:
            self._service.save_movements(movements, changed_movements=[movements[index]])
        except (OSError, *QT_ERRORS) as exc:
            QMessageBox.warning(self._host, "שגיאה בשמירה", f"השמירה נכשלה: {exc}")
            QTimer.singleShot(0, self._host, self._reload)  # show what is really stored
            return
        self._dirty = True
        if not self._pending:
            self._status.setText("✓ נשמר")
        if self._on_saved is not None:
            self._on_saved()

    def commit_open_edit(self) -> None:
        """Store a description that is still being typed (clicking a button does
        not take the focus away from it on macOS)."""
        widget = self._host.focusWidget()
        if widget is not None and any(t.isAncestorOf(widget) for t in self._tables):
            widget.clearFocus()

    # ── delete / undo ──
    def is_hidden(self, movement: BankMovement) -> bool:
        return bool(self._pending) and str(movement.id) == self._pending

    def request_delete(self, movement: BankMovement) -> None:
        self.commit_open_edit()
        self.commit_delete()  # the undo offer covers the last delete only
        self._pending = str(movement.id)
        self._reload()
        what = str(movement.description or movement.category or "").strip()
        amount = format_currency(abs(float(movement.amount)))
        self._status.setText(" · ".join(x for x in ("התנועה נמחקה", what, amount) if x))
        self.undo_btn.show()
        self._timer.start()

    def undo(self) -> None:
        if not self._pending:
            return
        self.commit_open_edit()
        self._clear_pending()
        self._status.setText("✓ המחיקה בוטלה")
        self._reload()

    def _clear_pending(self) -> None:
        self._timer.stop()
        self._pending = ""
        self.undo_btn.hide()
        self._status.setText(_AUTOSAVE_TEXT)

    def commit_delete(self) -> None:
        movement_id = self._pending
        if not movement_id:
            return
        self._clear_pending()
        try:
            self._delete(movement_id)
        except (OSError, *QT_ERRORS):
            pass  # reported below: the movement is still there
        if any(str(m.id) == movement_id for m in self._service.list_movements()):
            QMessageBox.warning(self._host, "מחיקה", "המחיקה נכשלה — התנועה לא נמחקה")
            self._reload()

    def finish(self) -> None:
        """The window is closing: store everything and refresh the page behind."""
        self.commit_open_edit()
        self.commit_delete()
        if self._dirty and self._on_changed is not None:
            self._dirty = False
            try:
                self._on_changed()
            except QT_ERRORS:
                pass
