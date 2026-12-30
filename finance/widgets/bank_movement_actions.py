from __future__ import annotations

from typing import Callable, Optional

from ..qt import QPushButton, QSizePolicy, Qt, QVBoxLayout, QWidget
from ..utils.safe import QT_ERRORS


class BankMovementActions(QWidget):
    """The one button under the menu that adds a movement."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        on_add: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SidebarActions")
        try:
            self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        except QT_ERRORS:
            pass

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.add_button = QPushButton("\u200f+  תנועה חדשה", self)
        self.add_button.setObjectName("SidebarNewMovementButton")
        self.add_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.add_button.setToolTip("הוספת הוצאה או הכנסה (⌘N / Ctrl+N)")
        if on_add is not None:
            self.add_button.clicked.connect(lambda _c=False: on_add())
        layout.addWidget(self.add_button)
