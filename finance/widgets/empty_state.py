from __future__ import annotations

from typing import Callable, Optional

from ..qt import QLabel, QPushButton, Qt, QVBoxLayout, QWidget


class EmptyState(QWidget):
    """What a page shows instead of an empty table: what is missing, and a
    button that does the next step."""

    def __init__(
        self,
        text: str,
        button_text: str,
        on_click: Callable[[], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setSpacing(14)
        lay.addStretch(1)
        label = QLabel(text, self)
        label.setObjectName("Subtitle")
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(label)
        self.button = QPushButton(button_text, self)
        self.button.setObjectName("PrimaryButton")
        self.button.clicked.connect(lambda _c=False: on_click())
        lay.addWidget(self.button, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)
