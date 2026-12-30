from __future__ import annotations

from typing import Any, Callable, Optional, Dict, List

from ..qt import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QDialog,
    QPushButton,
    Qt,
    QSizePolicy,
    QApplication,
    QTimer,
    QToolTip,
    QCursor,
    QIcon,
    QPixmap,
    QSize,
    Signal,
)
from ..data.provider import AccountsProvider, JsonFileAccountsProvider
from ..data.user_profile_store import UserProfileStore
from ..models.user import UserProfile
from ..utils.defaults import load_defaults
from ..widgets.sidebar import Sidebar
from ..widgets.bank_movement_actions import BankMovementActions
from ..widgets.action_history_table import ActionHistoryTable
from ..data.bank_movement_provider import JsonFileBankMovementProvider
from ..models.accounts import BankAccount, BudgetAccount, MoneyAccount
from ..data.action_history_provider import JsonFileActionHistoryProvider
from ..models.accounts_service import AccountsService
from ..models.bank_movement_service import BankMovementService, OverBudgetError
from ..models.movement_classifier import SimilarityBasedClassifier
from ..ui.bank_movement_dialog import BankMovementDialog
from ..ui.notifications_dialog import NotificationsDialog
from ..styles.theme import load_default_stylesheet, load_dark_stylesheet
from ..models.notifications_service import NotificationsService
from ..utils.safe import QT_ERRORS


class BasePage(QWidget):
    try:
        _sync_finished = Signal(int, str)
    except QT_ERRORS:
        _sync_finished = None
    _GLOBAL_SYNCING: bool = False
    _SYNC_ERROR: str = ""  # why the last manual sync failed; empty after a success

    def __init__(
        self,
        app_context: Optional[Dict[str, str]] = None,
        parent: Optional[QWidget] = None,
        provider: Optional[AccountsProvider] = None,
        navigate: Optional[Callable[[str], None]] = None,
        page_title: str = "",
        current_route: str = "",
    ) -> None:
        super().__init__(parent)
        self._app_context = app_context or {}
        self._provider: AccountsProvider = provider or JsonFileAccountsProvider()
        self._accounts: List = self._provider.list_accounts()
        self._navigate = navigate
        self._user_store = UserProfileStore()
        defaults = load_defaults()
        default_name = self._app_context.get("userName") or defaults.get(
            "default_full_name", "אורח"
        )
        self._user: UserProfile = self._user_store.load(
            default_full_name=default_name,
            accounts=self._accounts,
        )
        self._page_title = page_title
        self._current_route = current_route
        self._sidebar: Optional[Sidebar] = None
        self._theme_btn: Optional[QToolButton] = None
        self._content_col: Optional[QVBoxLayout] = None
        self._bank_movement_provider = JsonFileBankMovementProvider()
        self._history_provider = JsonFileActionHistoryProvider()
        self._accounts_service: AccountsService = AccountsService(
            self._provider,
            history_provider=self._history_provider,
            movements_provider=self._bank_movement_provider,
        )
        classifier = None
        try:
            classifier = SimilarityBasedClassifier()
            classifier.initialize()
        except QT_ERRORS:
            classifier = None
        self._bank_movement_service: BankMovementService = BankMovementService(
            self._bank_movement_provider,
            self._history_provider,
            classifier=classifier,
        )
        self._notifications_service = NotificationsService(
            accounts_provider=self._provider,
            movement_provider=self._bank_movement_provider,
            history_provider=self._history_provider,
        )
        self._bell_btn: Optional[QToolButton] = None
        self._bell_badge: Optional[QLabel] = None
        self._sync_btn: Optional[QToolButton] = None
        self._sync_label: Optional[QLabel] = None
        self._sync_in_progress: bool = False
        try:
            if (
                isinstance(self._app_context, dict)
                and "_balances_dirty" not in self._app_context
            ):
                self._app_context["_balances_dirty"] = "1"
        except QT_ERRORS:
            pass

        self._build_ui()
        try:
            if self._sync_finished is not None:
                self._sync_finished.connect(self._on_sync_finished)
        except QT_ERRORS:
            pass

    def _build_ui(self) -> None:
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        main_area = QWidget(self)
        main_col = QVBoxLayout(main_area)
        main_col.setContentsMargins(40, 40, 16, 40)
        main_col.setSpacing(16)

        header_container = self._build_header()
        try:
            header_container.setFixedHeight(56)
            header_container.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
            )
        except QT_ERRORS:
            pass
        main_col.addWidget(header_container, 0)

        content_area = QWidget(self)
        content_col = QVBoxLayout(content_area)
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(16)

        self._content_col = content_col

        self._build_content(content_col)
        main_col.addWidget(content_area, 1)

        selected_name = None
        try:
            value = self._app_context.get("selected_savings_account")
            if isinstance(value, str) and value:
                selected_name = value
        except QT_ERRORS:
            selected_name = None

        self._sidebar = Sidebar(
            self._user,
            self._user_store,
            self,
            app_context=self._app_context,
            navigate=self._navigate,
            current_route=self._current_route,
            accounts=self._accounts,
            selected_savings_account=selected_name,
        )

        try:
            self._sidebar.setFixedWidth(240)
            self._sidebar.setSizePolicy(
                QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding
            )
        except QT_ERRORS:
            pass

        sidebar_container = QWidget(self)
        sidebar_layout = QVBoxLayout(sidebar_container)
        sidebar_layout.setContentsMargins(0, 40, 16, 40)
        sidebar_layout.setSpacing(12)
        sidebar_layout.addWidget(self._sidebar, 1)

        self._bank_actions = BankMovementActions(
            parent=sidebar_container,
            on_add_income=self._on_add_income,
            on_add_outcome=self._on_add_outcome,
        )
        sidebar_layout.addWidget(self._bank_actions, 0)

        layout.addWidget(main_area, 1)
        layout.addWidget(sidebar_container, 0)

        self.setLayout(layout)

        try:
            self._refresh_sync_button_state()
        except QT_ERRORS:
            pass

    def _build_header(self) -> QWidget:
        header_container = QWidget(self)
        header_container.setObjectName("Sidebar")
        try:
            header_container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        except QT_ERRORS:
            pass

        header_layout = QHBoxLayout(header_container)
        header_layout.setContentsMargins(12, 8, 12, 8)
        header_layout.setSpacing(12)

        left_buttons = self._build_header_left_buttons()
        for btn in left_buttons:
            try:
                self._style_header_button(btn)
            except QT_ERRORS:
                pass
            header_layout.addWidget(btn)

        bell_wrap = QWidget(header_container)
        try:
            bell_wrap.setFixedSize(44, 44)
        except QT_ERRORS:
            pass

        self._bell_btn = QToolButton(bell_wrap)
        self._bell_btn.setObjectName("HeaderIconButton")
        self._bell_btn.setToolTip("התראות")
        try:
            from ..utils.icons import apply_icon
            apply_icon(self._bell_btn, "bell", size=20, is_dark=self._is_dark_theme())
        except QT_ERRORS:
            self._bell_btn.setText("🔔")
        self._bell_btn.clicked.connect(self._open_notifications)
        try:
            self._bell_btn.setFixedSize(44, 44)
        except QT_ERRORS:
            pass
        try:
            self._bell_btn.setStyleSheet("padding: 0px;")
        except QT_ERRORS:
            pass
        try:
            self._bell_btn.setAutoRaise(True)
        except QT_ERRORS:
            pass
        try:
            bell_layout = QHBoxLayout(bell_wrap)
            bell_layout.setContentsMargins(0, 0, 0, 0)
            bell_layout.setSpacing(0)
            bell_layout.addWidget(self._bell_btn, 0, Qt.AlignmentFlag.AlignCenter)
        except QT_ERRORS:
            pass

        self._bell_badge = QLabel(bell_wrap)
        self._bell_badge.setObjectName("NotificationsBadge")
        try:
            self._bell_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._bell_badge.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
            )
        except QT_ERRORS:
            pass
        try:
            self._bell_badge.setVisible(False)
        except QT_ERRORS:
            pass
        try:
            self._bell_badge.adjustSize()
            self._bell_badge.move(30, -2)
        except QT_ERRORS:
            pass

        header_layout.addWidget(bell_wrap)

        sync_wrap = QWidget(header_container)
        try:
            sync_wrap.setFixedSize(44, 44)
        except QT_ERRORS:
            pass
        self._sync_btn = QToolButton(sync_wrap)
        self._sync_btn.setObjectName("HeaderIconButton")
        self._sync_btn.setText("")
        self._sync_btn.setToolTip("סנכרן עכשיו")
        self._sync_btn.clicked.connect(self._on_sync_clicked)
        try:
            self._sync_btn.setFixedSize(44, 44)
        except QT_ERRORS:
            pass
        try:
            self._sync_btn.setStyleSheet("padding: 0px;")
        except QT_ERRORS:
            pass
        try:
            self._sync_btn.setAutoRaise(True)
        except QT_ERRORS:
            pass
        try:
            wrap_layout = QHBoxLayout(sync_wrap)
            wrap_layout.setContentsMargins(0, 0, 0, 0)
            wrap_layout.setSpacing(0)
            wrap_layout.addWidget(self._sync_btn, 0, Qt.AlignmentFlag.AlignCenter)
        except QT_ERRORS:
            pass
        try:
            self._update_sync_icon()
        except QT_ERRORS:
            pass
        header_layout.addWidget(sync_wrap)
        self._sync_label = QLabel("", header_container)
        self._sync_label.setObjectName("Subtitle")
        header_layout.addWidget(self._sync_label)
        self._sync_label_timer = QTimer(self)
        self._sync_label_timer.setInterval(60_000)
        self._sync_label_timer.timeout.connect(self._refresh_sync_label)
        self._sync_label_timer.start()

        self._theme_btn = self._build_theme_toggle_button()
        header_layout.addWidget(self._theme_btn)

        header_layout.addStretch(1)

        header_title = QLabel(self._page_title, self)
        header_title.setObjectName("HeaderTitle")
        header_layout.addWidget(header_title)

        return header_container

    def on_route_activated(self) -> None:
        self._refresh_notifications_badge()
        self._refresh_sync_button_state()
        try:
            if self._sidebar is not None:
                self._sidebar.refresh_profile()
        except QT_ERRORS:
            pass

    def on_route_deactivated(self) -> None:
        """Another page is about to be shown, or the app is closing."""

    def _refresh_sync_label(self) -> None:
        """When the data was last synced (or that the last try failed), next to
        the sync button. Empty while logged out."""
        if self._sync_label is None:
            return
        from ..models.last_sync import last_sync_text

        error = BasePage._SYNC_ERROR
        self._sync_label.setText("הסנכרון נכשל" if error else last_sync_text())
        self._sync_label.setToolTip(error)

    def _refresh_sync_button_state(self) -> None:
        self._refresh_sync_label()
        btn = self._sync_btn
        if btn is None:
            return
        global_syncing = False
        try:
            global_syncing = bool(BasePage._GLOBAL_SYNCING)
        except QT_ERRORS:
            global_syncing = False

        if self._sync_in_progress or global_syncing:
            try:
                btn.setEnabled(False)
                btn.setToolTip("מסנכרן...")
                try:
                    from ..utils.icons import apply_icon
                    apply_icon(btn, "hourglass", size=20, is_dark=self._is_dark_theme())
                except QT_ERRORS:
                    btn.setIcon(QIcon())
                    btn.setText("⏳")
            except QT_ERRORS:
                pass
            return
        try:
            self._update_sync_icon()
        except QT_ERRORS:
            try:
                from ..utils.icons import apply_icon
                apply_icon(btn, "refresh", size=20, is_dark=self._is_dark_theme())
            except QT_ERRORS:
                try:
                    btn.setIcon(QIcon())
                    btn.setText("🔄")
                except QT_ERRORS:
                    pass
        try:
            from ..models.firebase_session import FirebaseSessionStore

            s = FirebaseSessionStore().load()
            ok = bool(
                s.is_logged_in and str(getattr(s, "workspace_id", "") or "").strip()
            )
            btn.setEnabled(True)
            btn.setToolTip(
                "סנכרן עכשיו" if ok else "כדי לסנכרן צריך להתחבר לחשבון בהגדרות"
            )
        except QT_ERRORS:
            try:
                btn.setEnabled(True)
            except QT_ERRORS:
                pass

    def _on_sync_clicked(self) -> None:
        if self._sync_in_progress:
            return
        try:
            from ..models.firebase_session import FirebaseSessionStore

            s = FirebaseSessionStore().load()
            wid = str(getattr(s, "workspace_id", "") or "").strip()
            if not (s.is_logged_in and wid):
                try:
                    from ..qt import QMessageBox
                    msg = QMessageBox(self)
                    msg.setWindowTitle("סנכרון")
                    msg.setText("כדי לסנכרן צריך להתחבר לחשבון: הגדרות ← שיתוף וסנכרון")
                    msg.setIcon(QMessageBox.Icon.Information)
                    msg.exec()
                except QT_ERRORS:
                    try:
                        QToolTip.showText(
                            QCursor.pos(),
                            "כדי לסנכרן צריך להתחבר לחשבון: הגדרות ← שיתוף וסנכרון",
                        )
                    except QT_ERRORS:
                        pass
                return
        except QT_ERRORS:
            return

        try:
            BasePage._GLOBAL_SYNCING = True
        except QT_ERRORS:
            pass
        self._sync_in_progress = True
        try:
            if self._sync_btn is not None:
                self._sync_btn.setEnabled(False)
                try:
                    self._update_sync_icon()
                except QT_ERRORS:
                    try:
                        from ..utils.icons import apply_icon
                        apply_icon(self._sync_btn, "hourglass", size=20, is_dark=self._is_dark_theme())
                    except QT_ERRORS:
                        self._sync_btn.setText("⏳")
                self._sync_btn.setToolTip("מסנכרן...")
        except QT_ERRORS:
            pass

        def _run() -> None:
            pulled = 0
            err: Optional[str] = None
            try:
                from ..models.firebase_movements_sync import (
                    FirebaseMovementsSyncService,
                )

                pulled, _ = FirebaseMovementsSyncService().sync_now(allow_push=True)
            except QT_ERRORS as e:
                err = str(e)
            try:
                if self._sync_finished is not None:
                    self._sync_finished.emit(int(pulled), str(err or ""))
                    return
            except QT_ERRORS:
                pass
            try:
                _pulled = int(pulled)
                _err = str(err or "")
                from ..qt import QTimer
                QTimer.singleShot(0, self, lambda: self._on_sync_finished(_pulled, _err))
            except QT_ERRORS:
                pass

        try:
            import threading

            threading.Thread(target=_run, daemon=True).start()
        except QT_ERRORS:
            _run()

    def _on_sync_finished(self, pulled: int, err: str) -> None:
        BasePage._SYNC_ERROR = str(err or "")
        self._sync_in_progress = False
        try:
            BasePage._GLOBAL_SYNCING = False
        except QT_ERRORS:
            pass
        try:
            self._update_sync_icon()
        except QT_ERRORS:
            try:
                if self._sync_btn is not None:
                    from ..utils.icons import apply_icon
                    apply_icon(self._sync_btn, "refresh", size=20, is_dark=self._is_dark_theme())
            except QT_ERRORS:
                try:
                    if self._sync_btn is not None:
                        self._sync_btn.setText("🔄")
                except QT_ERRORS:
                    pass
        self._refresh_sync_button_state()

        try:
            try:
                if isinstance(self._app_context, dict):
                    self._app_context["_balances_dirty"] = "1"
            except QT_ERRORS:
                pass
            self._load_and_refresh_accounts()
        except QT_ERRORS:
            pass

        try:
            from ..models.workspace_ml_trainer import WorkspaceMLTrainer

            trainer = WorkspaceMLTrainer()
            cls = getattr(self._bank_movement_service, "classifier", None)
            if cls is not None:
                try:
                    movements = self._bank_movement_service.list_movements()
                except QT_ERRORS:
                    movements = []
                trainer.rebuild_training_file(movements=movements, classifier=cls)
                try:
                    cls.reload()
                except QT_ERRORS:
                    pass
        except QT_ERRORS:
            pass

        try:
            history_table = self._find_history_table()
            if history_table is not None:
                try:
                    history = self._history_provider.list_history()
                except QT_ERRORS:
                    history = []
                try:
                    history_table.set_history(history)
                except QT_ERRORS:
                    pass
        except QT_ERRORS:
            pass

        try:
            self._refresh_notifications_badge()
        except QT_ERRORS:
            pass

        if err:
            try:
                QToolTip.showText(QCursor.pos(), f"שגיאת סנכרון: {err}")
            except QT_ERRORS:
                pass
        else:
            try:
                QToolTip.showText(QCursor.pos(), f"סונכרן בהצלחה ({int(pulled)})")
            except QT_ERRORS:
                pass
        try:
            self.on_route_activated()
        except QT_ERRORS:
            pass

    def _open_notifications(self) -> None:
        try:
            if not bool(self._notifications_service.is_enabled()):
                dlg = QDialog(self)
                dlg.setWindowTitle("התראות")
                try:
                    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                except QT_ERRORS:
                    try:
                        dlg.setLayoutDirection(Qt.RightToLeft)
                    except QT_ERRORS:
                        pass
                layout = QVBoxLayout(dlg)
                layout.setContentsMargins(24, 20, 24, 20)
                layout.setSpacing(12)

                msg = QLabel("ההתראות כבויות. ניתן להפעיל אותן בעמוד ההגדרות.", dlg)
                try:
                    msg.setAlignment(Qt.AlignmentFlag.AlignHCenter)
                except QT_ERRORS:
                    pass
                layout.addWidget(msg)

                close_btn = QPushButton("סגור", dlg)
                close_btn.clicked.connect(dlg.accept)
                try:
                    layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignHCenter)
                except QT_ERRORS:
                    layout.addWidget(close_btn)

                dlg.exec()
                return
        except QT_ERRORS:
            pass
        try:
            dlg = NotificationsDialog(service=self._notifications_service, parent=None)
            dlg.exec()
        except QT_ERRORS:
            return
        self._refresh_notifications_badge()

    def _refresh_notifications_badge(self) -> None:
        if self._bell_btn is None:
            return
        try:
            self._notifications_service.refresh()
            count = int(self._notifications_service.unread_count())
            tip = "התראות" if count <= 0 else f"התראות ({count})"
            self._bell_btn.setToolTip(tip)
            if self._bell_badge is not None:
                if count <= 0:
                    self._bell_badge.setVisible(False)
                else:
                    text = str(count) if count < 100 else "99+"
                    self._bell_badge.setText(text)
                    try:
                        if count < 10:
                            w = 16
                        else:
                            self._bell_badge.adjustSize()
                            w = max(16, int(self._bell_badge.sizeHint().width()) + 10)
                        self._bell_badge.setFixedSize(w, 16)
                        self._bell_badge.move(36 - w + 2, -2)
                    except QT_ERRORS:
                        pass
                    self._bell_badge.setVisible(True)
        except QT_ERRORS:
            pass

    def _make_nav_icon_button(
        self, icon: str, tooltip: str, route: str, *, fallback: str = "⚙"
    ) -> QToolButton:
        """A header icon-button (``IconButton``) that navigates to ``route``.
        Shared so the gear/back header buttons aren't copy-pasted per page."""
        btn = QToolButton(self)
        btn.setObjectName("IconButton")
        try:
            from ..utils.icons import apply_icon

            apply_icon(btn, icon, size=20, is_dark=self._is_dark_theme())
        except QT_ERRORS:
            btn.setText(fallback)
        btn.setToolTip(tooltip)
        navigate = self._navigate
        if navigate is not None:
            btn.clicked.connect(lambda: navigate(route))
        return btn

    def _build_header_left_buttons(self) -> List[QToolButton]:
        # Default: a settings gear. Pages wanting something else override this.
        return [self._make_nav_icon_button("gear", "הגדרות", "settings")]

    def _content_panel(
        self, title: str, inner: QWidget, parent: Optional[QWidget] = None
    ) -> QWidget:
        """A titled ``ContentPanel`` card wrapping ``inner`` (stretched). Shared
        so pages don't re-implement the same panel skeleton."""
        panel = QWidget(parent if parent is not None else self)
        panel.setObjectName("ContentPanel")
        try:
            panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        except QT_ERRORS:
            pass
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)
        ttl = QLabel(title, panel)
        ttl.setObjectName("PanelTitle")
        lay.addWidget(ttl)
        lay.addWidget(inner, 1)
        return panel

    def _make_stat_card(
        self,
        object_name: str,
        title: str,
        value: str,
        *,
        subtitle: str = "",
        min_height: int = 118,
        spacing: int = 6,
        parent: Optional[QWidget] = None,
    ) -> QWidget:
        """A centered stat card (title + large value, optional subtitle). Shared
        so the home/accounts/savings summary cards aren't re-implemented."""
        card = QWidget(parent if parent is not None else self)
        card.setObjectName(object_name)
        try:
            card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            card.setSizePolicy(
                QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
            )
            card.setMinimumHeight(min_height)
            card.setMaximumHeight(150)
        except QT_ERRORS:
            pass
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(spacing)
        t = QLabel(title, card)
        t.setObjectName("StatTitle")
        v = QLabel(value, card)
        v.setObjectName("StatValueLarge")
        lay.addStretch(1)
        lay.addWidget(t, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(v, 0, Qt.AlignmentFlag.AlignHCenter)
        if subtitle:
            s = QLabel(subtitle, card)
            s.setObjectName("StatSubtle")
            try:
                s.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            except QT_ERRORS:
                pass
            lay.addWidget(s, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)
        return card

    def _clear_content_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            else:
                sub_layout = item.layout()
                if sub_layout is not None:
                    self._clear_layout_recursive(sub_layout)
                    sub_layout.deleteLater()

    def _clear_layout_recursive(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            else:
                sub_layout = item.layout()
                if sub_layout is not None:
                    self._clear_layout_recursive(sub_layout)
                    sub_layout.deleteLater()

    def _on_add_income(self) -> None:
        self._open_bank_movement_dialog(is_income=True)

    def _on_add_outcome(self) -> None:
        self._open_bank_movement_dialog(is_income=False)

    def _open_bank_movement_dialog(self, is_income: bool) -> None:
        try:
            if self._accounts_service is not None:
                self._accounts = list(self._accounts_service.load_accounts() or [])
        except QT_ERRORS:
            pass

        try:
            bank_accounts: List[MoneyAccount] = [
                acc
                for acc in self._accounts
                if isinstance(acc, (BankAccount, BudgetAccount))
                and bool(getattr(acc, "active", False))
            ]
        except QT_ERRORS:
            bank_accounts = []

        categories: list[str] = []
        provider = self._bank_movement_provider
        try:
            if hasattr(provider, "list_categories_for_type"):
                categories = provider.list_categories_for_type(is_income)
            else:
                categories = provider.list_categories()
        except QT_ERRORS:
            categories = []

        on_category_added = None
        try:
            if hasattr(provider, "add_category_for_type"):

                def _on_cat_added(
                    name: str, parent: str = "", *, _prov=provider, _is_income=is_income
                ) -> None:
                    try:
                        if not _is_income and parent and hasattr(_prov, "add_expense_category"):
                            _prov.add_expense_category(name, parent)
                        else:
                            _prov.add_category_for_type(name, _is_income)
                    except QT_ERRORS:
                        pass
                    try:
                        from ..models.firebase_movements_sync import (
                            FirebaseMovementsSyncService,
                        )

                        FirebaseMovementsSyncService().sync_categories_only()
                    except QT_ERRORS:
                        pass

                on_category_added = _on_cat_added
            elif hasattr(provider, "add_category"):
                on_category_added = getattr(provider, "add_category")
        except QT_ERRORS:
            on_category_added = None

        suggest: Optional[Callable[[str, float], Any]] = None
        service_for_suggest = self._bank_movement_service
        if not is_income and service_for_suggest is not None:
            _allowed = list(categories)

            def _suggest(description: str, amount: float) -> Any:
                return service_for_suggest.suggest_for_entry(description, amount, _allowed)

            suggest = _suggest
        elif is_income and service_for_suggest is not None:
            try:
                suggest = service_for_suggest.income_suggester(list(categories))
            except QT_ERRORS:
                suggest = None

        dialog = BankMovementDialog(
            bank_accounts,
            categories,
            is_income,
            parent=None,
            on_category_added=on_category_added,
            suggest_category=suggest,
        )
        result = dialog.exec()
        if not result:
            return
        movement = dialog.get_movement()
        if movement is None:
            return

        service = self._bank_movement_service
        if service is not None:
            try:
                self._accounts = service.apply_movement(
                    self._accounts,
                    movement,
                    is_income_hint=is_income,
                    record_history=True,
                )
                try:
                    if isinstance(self._app_context, dict):
                        self._app_context["_balances_dirty"] = "1"
                except QT_ERRORS:
                    pass
            except OverBudgetError as obe:
                # Ask user whether to proceed despite exceeding the budget.
                try:
                    from ..qt import QMessageBox
                    answer = QMessageBox.warning(
                        None,
                        "חריגה מהתקציב",
                        f"{obe}\n\nהאם להוסיף את ההוצאה בכל זאת?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    if answer != QMessageBox.StandardButton.Yes:
                        return
                    self._accounts = service.apply_movement(
                        self._accounts,
                        movement,
                        is_income_hint=is_income,
                        record_history=True,
                        allow_over_budget=True,
                    )
                    try:
                        if isinstance(self._app_context, dict):
                            self._app_context["_balances_dirty"] = "1"
                    except QT_ERRORS:
                        pass
                except OverBudgetError:
                    return
                except QT_ERRORS:
                    return
            except QT_ERRORS as e:
                try:
                    from ..qt import QMessageBox
                    QMessageBox.warning(None, "לא ניתן להוסיף הוצאה", str(e))
                except QT_ERRORS:
                    pass
                return

        try:
            history_table = self._find_history_table()
            if history_table is not None and hasattr(
                self._history_provider, "list_history"
            ):
                try:
                    history = self._history_provider.list_history()
                except QT_ERRORS:
                    history = []
                try:
                    history_table.set_history(history)
                except QT_ERRORS:
                    pass
        except QT_ERRORS:
            pass

        self._save_and_refresh_accounts()

    def _delete_movement(self, movement_id: str) -> None:
        """Delete a movement, and store and show the balances without it."""
        movement_id = str(movement_id or "").strip()
        if not movement_id:
            return
        try:
            self._accounts = self._bank_movement_service.delete_movement(
                self._accounts, movement_id=movement_id, record_history=True
            )
        except QT_ERRORS:
            return
        try:
            self._accounts_service.save_all(self._accounts)
        except QT_ERRORS:
            pass
        self._load_and_refresh_accounts()

    def _load_and_refresh_accounts(self) -> None:
        if self._accounts_service is not None:
            try:
                self._accounts = self._accounts_service.load_accounts()
            except QT_ERRORS:
                pass

        try:
            dirty = True
            try:
                if isinstance(self._app_context, dict):
                    dirty = (
                        str(self._app_context.get("_balances_dirty", "1") or "1") != "0"
                    )
            except QT_ERRORS:
                dirty = True

            if (
                dirty
                and hasattr(self, "_bank_movement_service")
                and self._bank_movement_service is not None
            ):
                self._accounts = (
                    self._bank_movement_service.recalculate_account_balances(
                        self._accounts
                    )
                )
                try:
                    if isinstance(self._app_context, dict):
                        self._app_context["_balances_dirty"] = "0"
                except QT_ERRORS:
                    pass
        except QT_ERRORS:
            pass

        if self._sidebar is not None and hasattr(self._sidebar, "update_accounts"):
            try:
                self._sidebar.update_accounts(self._accounts)
            except QT_ERRORS:
                pass

    def _save_and_refresh_accounts(self) -> None:
        svc = self._accounts_service
        if svc is None:
            try:
                svc = AccountsService(
                    self._provider, history_provider=self._history_provider
                )
                self._accounts_service = svc
            except QT_ERRORS:
                svc = None

        if svc is not None:
            try:
                self._accounts = svc.save_preserving_bank_baselines(self._accounts)
            except QT_ERRORS:
                pass

        self._load_and_refresh_accounts()

        if isinstance(self._content_col, QVBoxLayout):
            layout = self._content_col
            while layout.count():
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self._build_content(layout)

    def _build_theme_toggle_button(self) -> QToolButton:
        theme_btn = QToolButton(self)
        theme_btn.setObjectName("HeaderIconButton")
        theme_btn.setCheckable(True)
        try:
            theme_btn.setFixedSize(44, 44)
        except QT_ERRORS:
            pass
        try:
            theme_btn.setStyleSheet("padding: 0px;")
        except QT_ERRORS:
            pass
        try:
            theme_btn.setAutoRaise(True)
        except QT_ERRORS:
            pass

        app = QApplication.instance()
        current_theme = "light"
        if app is not None:
            try:
                current_theme = str(app.property("theme") or "light")
            except QT_ERRORS:
                current_theme = "light"
        is_dark = current_theme == "dark"
        theme_btn.setChecked(is_dark)
        theme_btn.setToolTip("מצב כהה / מצב בהיר")
        try:
            from ..utils.icons import apply_icon
            apply_icon(theme_btn, "moon" if is_dark else "sun", size=20, is_dark=is_dark)
        except QT_ERRORS:
            theme_btn.setText("🌙" if is_dark else "☀")

        def on_theme_toggled(checked: bool) -> None:
            app_ = QApplication.instance()
            if app_ is None:
                return
            try:
                if checked:
                    setter = getattr(app_, "setProperty", None)
                    if callable(setter):
                        setter("theme", "dark")
                    ss = getattr(app_, "setStyleSheet", None)
                    if callable(ss):
                        ss(load_dark_stylesheet())
                    try:
                        from ..utils.icons import apply_icon
                        apply_icon(theme_btn, "moon", size=20, is_dark=True)
                    except QT_ERRORS:
                        theme_btn.setText("🌙")
                else:
                    setter = getattr(app_, "setProperty", None)
                    if callable(setter):
                        setter("theme", "light")
                    ss = getattr(app_, "setStyleSheet", None)
                    if callable(ss):
                        ss(load_default_stylesheet())
                    try:
                        from ..utils.icons import apply_icon
                        apply_icon(theme_btn, "sun", size=20, is_dark=False)
                    except QT_ERRORS:
                        theme_btn.setText("☀")
            except QT_ERRORS:
                pass
            try:
                self._on_theme_changed(checked)
            except QT_ERRORS:
                pass

        theme_btn.toggled.connect(on_theme_toggled)
        return theme_btn

    def _style_header_button(self, btn: QToolButton) -> None:
        try:
            current = str(btn.objectName() or "")
        except QT_ERRORS:
            current = ""
        if current in ("", "IconButton", "SyncHeaderButton"):
            try:
                btn.setObjectName("HeaderIconButton")
            except QT_ERRORS:
                pass
        try:
            btn.setFixedSize(44, 44)
        except QT_ERRORS:
            pass
        try:
            btn.setStyleSheet("padding: 0px;")
        except QT_ERRORS:
            pass
        try:
            btn.setAutoRaise(True)
        except QT_ERRORS:
            pass

    def _is_dark_theme(self) -> bool:
        app = QApplication.instance()
        theme = "light"
        if app is not None:
            try:
                theme = str(app.property("theme") or "light")
            except QT_ERRORS:
                theme = "light"
        return theme == "dark"

    def _update_sync_icon(self) -> None:
        btn = self._sync_btn
        if btn is None:
            return
        is_dark = self._is_dark_theme()
        try:
            from ..utils.icons import apply_icon
            if self._sync_in_progress:
                apply_icon(btn, "hourglass", size=20, is_dark=is_dark)
            else:
                apply_icon(btn, "refresh", size=20, is_dark=is_dark)
        except QT_ERRORS:
            try:
                btn.setIcon(QIcon())
            except QT_ERRORS:
                pass
            btn.setText("⏳" if self._sync_in_progress else "🔄")

    def _refresh_all_svg_icons(self, is_dark: bool) -> None:
        """Re-render every SVG icon button in this page for the new theme."""
        try:
            from ..utils.icons import refresh_icon
            from ..qt import QToolButton as _QTB
            for btn in self.findChildren(_QTB):
                try:
                    if btn.property("svg_icon"):
                        refresh_icon(btn, is_dark)
                except QT_ERRORS:
                    pass
        except QT_ERRORS:
            pass

    def _on_theme_changed(self, is_dark: bool) -> None:
        if self._theme_btn is not None:
            self._theme_btn.setChecked(is_dark)
            try:
                from ..utils.icons import apply_icon
                apply_icon(self._theme_btn, "moon" if is_dark else "sun", size=20, is_dark=is_dark)
            except QT_ERRORS:
                self._theme_btn.setText("🌙" if is_dark else "☀")
        try:
            self._refresh_all_svg_icons(is_dark)
        except QT_ERRORS:
            pass

        try:
            self._update_sync_icon()
        except QT_ERRORS:
            pass

        # Update password "eye" icons globally (Settings page may not be active / may not receive callbacks).
        try:
            self._update_password_eye_icons(is_dark)
        except QT_ERRORS:
            pass

        if self._sidebar is not None:
            if hasattr(self._sidebar, "_update_button_width"):
                try:
                    QTimer.singleShot(100, self._sidebar, self._sidebar._update_button_width)
                except QT_ERRORS:
                    pass

            if hasattr(self._sidebar, "_savings_section"):
                try:
                    self._sidebar._savings_section.refresh_theme()
                except QT_ERRORS:
                    pass
            if hasattr(self._sidebar, "_bank_section"):
                try:
                    self._sidebar._bank_section.refresh_theme()
                except QT_ERRORS:
                    pass

        try:
            history_table = self._find_history_table()
            if history_table is not None and hasattr(history_table, "_update_table"):
                history_table._update_table()
        except QT_ERRORS:
            pass

    def _update_password_eye_icons(self, is_dark: bool) -> None:
        """
        Ensure the password eye icon switches with theme even if a page-specific callback didn't fire.
        """
        name = "eye_icon_dark" if bool(is_dark) else "eye_icon"
        try:
            from ..utils.resources import find_first_existing

            icon_path = find_first_existing(
                (
                    f"data/assets/icons/{name}.png",
                    f"Finance/data/assets/icons/{name}.png",
                )
            )
        except QT_ERRORS:
            icon_path = None

        top = self.window()
        if top is None:
            top = self
        try:
            buttons = top.findChildren(QToolButton)
        except QT_ERRORS:
            buttons = []

        if not buttons:
            return

        for btn in buttons:
            try:
                if str(btn.objectName() or "") != "PasswordEye":
                    continue
            except QT_ERRORS:
                continue

            if icon_path is None:
                try:
                    btn.setIcon(QIcon())
                    btn.setText("👁")
                except QT_ERRORS:
                    pass
                continue

            try:
                pixmap = QPixmap(str(icon_path))
                if pixmap.isNull():
                    btn.setIcon(QIcon())
                    btn.setText("👁")
                    continue
                try:
                    scaled = pixmap.scaled(
                        QSize(24, 24),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    btn.setIconSize(QSize(24, 24))
                except QT_ERRORS:
                    scaled = pixmap.scaled(24, 24)
                btn.setIcon(QIcon(scaled))
                btn.setText("")
                btn.update()
                btn.repaint()
            except QT_ERRORS:
                try:
                    btn.setIcon(QIcon())
                    btn.setText("👁")
                except QT_ERRORS:
                    pass

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._theme_btn is not None:
            app = QApplication.instance()
            current_theme = "light"
            if app is not None:
                try:
                    current_theme = str(app.property("theme") or "light")
                except QT_ERRORS:
                    current_theme = "light"
            is_dark = current_theme == "dark"
            self._theme_btn.blockSignals(True)
            self._theme_btn.setChecked(is_dark)
            try:
                from ..utils.icons import apply_icon
                apply_icon(self._theme_btn, "moon" if is_dark else "sun", size=20, is_dark=is_dark)
            except QT_ERRORS:
                self._theme_btn.setText("🌙" if is_dark else "☀")
            self._theme_btn.blockSignals(False)
            try:
                self._update_password_eye_icons(is_dark)
            except QT_ERRORS:
                pass

        # Ensure sync button reflects any in-progress sync when the page becomes visible.
        try:
            self._refresh_sync_button_state()
        except QT_ERRORS:
            pass

    def _build_content(self, main_col: QVBoxLayout) -> None:
        raise NotImplementedError("Subclasses must implement _build_content()")

    def _find_history_table(self) -> Optional[ActionHistoryTable]:
        widget = self.findChild(ActionHistoryTable)
        if widget is not None:
            return widget
        top_level = self.window()
        if top_level is not None:
            for child in top_level.findChildren(ActionHistoryTable):
                if child is not None:
                    return child
        return None

    def set_selected_savings_account(self, account_name: str) -> None:
        try:
            self._app_context["selected_savings_account"] = account_name
        except QT_ERRORS:
            pass

    def set_selected_bank_account(self, account_name: str) -> None:
        try:
            self._app_context["selected_bank_account"] = account_name
        except QT_ERRORS:
            pass

    def set_selected_asset(self, asset_id: str) -> None:
        try:
            self._app_context["selected_mortgage_id"] = str(asset_id)
        except QT_ERRORS:
            pass
