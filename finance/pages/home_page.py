from __future__ import annotations

from datetime import date
from typing import Callable, Dict, List, Optional

from ..qt import (
    QHBoxLayout,
    Qt,
    QTimer,
    QVBoxLayout,
    QWidget,
)
from ..data.provider import AccountsProvider
from ..models.accounts_service import AccountsService
from ..models.bank_movement import BankMovement
from ..models.home_summary import month_and_usual
from ..models.overview import AccountsOverview
from ..models.mortgage_service import MortgageService
from ..models.yearly_report_service import YearlyReportService
from ..widgets.accounts_pie_chart import AccountsPieChart
from ..widgets.monthly_cashflow_chart import MonthlyCashflowChart
from ..widgets.action_history_table import ActionHistoryTable
from .base_page import BasePage
from ..utils.safe import QT_ERRORS


def _shekels(value: float) -> str:
    """Whole shekels: agorot only get in the way when comparing at a glance."""
    amount = f"₪{abs(value):,.0f}"
    # The mark keeps the minus on the left of the amount inside Hebrew text.
    return f"\u200e-{amount}" if value <= -0.5 else amount


class HomePage(BasePage):
    def __init__(
        self,
        app_context: Optional[Dict[str, str]] = None,
        parent: Optional[QWidget] = None,
        provider: Optional[AccountsProvider] = None,
        navigate: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(
            app_context=app_context,
            parent=parent,
            provider=provider,
            navigate=navigate,
            page_title="לוח בקרה",
            current_route="home",
        )
        self._accounts_service = AccountsService(
            self._provider, history_provider=self._history_provider
        )

    def _build_content(self, main_col: QVBoxLayout) -> None:
        overview = AccountsOverview.for_home(self._accounts)

        parent_widget = main_col.parentWidget()
        if parent_widget is None:
            parent_widget = self

        # ── net worth of assets (non-liquid), folded into the headline total ──
        try:
            assets_net = MortgageService().total_assets_net()
        except QT_ERRORS:
            assets_net = 0.0
        movements = self._bank_movement_service.list_movements()

        main_col.addLayout(self._month_cards(parent_widget, overview, assets_net, movements), 0)

        # ── middle row: cash-flow bars + accounts donut ──
        bars = MonthlyCashflowChart(parent_widget)
        try:
            window = YearlyReportService(self._bank_movement_provider).get_window_nets(
                6, include_one_time=False
            )
            bars.set_data([net for _, net in window], [label for label, _ in window])
        except QT_ERRORS:
            pass
        bars_panel = self._content_panel("תזרים חודשי", bars, parent_widget)

        asset_slices = [("נכסים", assets_net)] if assets_net > 0.5 else []
        donut = AccountsPieChart(
            accounts=overview.accounts,
            parent=parent_widget,
            extra_slices=asset_slices,
        )
        donut_panel = self._content_panel("פילוח חשבונות", donut, parent_widget)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(16)
        charts_row.addWidget(bars_panel, 3)
        charts_row.addWidget(donut_panel, 2)
        main_col.addLayout(charts_row, 3)

        # ── bottom row: recent activity (full width) ──
        activity_panel = QWidget(parent_widget)
        activity_panel.setObjectName("ContentPanel")
        try:
            activity_panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        except QT_ERRORS:
            pass
        activity_layout = QVBoxLayout(activity_panel)
        activity_layout.setContentsMargins(6, 6, 6, 8)
        activity_layout.setSpacing(0)

        try:
            history = self._history_provider.list_history()
        except QT_ERRORS:
            history = []
        categories = []
        try:
            categories = self._bank_movement_service.list_categories(is_income=False)
        except QT_ERRORS:
            categories = []

        history_table = ActionHistoryTable(
            history=history,
            max_rows=6,
            parent=activity_panel,
            categories=categories,
            movement_service=self._bank_movement_service,
            # Deferred: the table that calls this is rebuilt too.
            on_saved=lambda: QTimer.singleShot(0, self, self._rebuild),
            history_provider=self._history_provider,
        )
        activity_layout.addWidget(history_table, 1)
        main_col.addWidget(activity_panel, 2)

    def _month_cards(
        self,
        parent: QWidget,
        overview: AccountsOverview,
        assets_net: float,
        movements: List[BankMovement],
    ) -> QHBoxLayout:
        """Everything the user owns, then this month next to a usual one."""
        today = date.today()
        now, usual = month_and_usual(movements, today.year, today.month)

        def average(amount: Optional[float]) -> str:
            return "" if amount is None else f"ממוצע חודשי {_shekels(amount)}"

        def one_time(amount: float) -> str:
            return f"לא כולל {_shekels(amount)} חד־פעמי" if amount else ""

        # One short line on a card; the one-time amounts are in its tooltip.
        one_time_left = "\n".join(
            f"{name}: {one_time(amount)}"
            for name, amount in (("הכנסות", now.one_time_income), ("הוצאות", now.one_time_spent))
            if amount
        )
        cards = (
            ("DashHeroYellow", "סה״כ שווי", overview.total_all + assets_net,
             f"נזיל {_shekels(overview.total_liquid)}", "", 4),
            ("MonthIncomeCard", "הכנסות החודש", now.income,
             average(None if usual is None else usual.income), one_time(now.one_time_income), 3),
            ("MonthExpenseCard", "הוצאות החודש", now.spent,
             average(None if usual is None else usual.spent), one_time(now.one_time_spent), 3),
            ("DashCard", "נשאר החודש", now.left,
             average(None if usual is None else usual.left), one_time_left, 3),
        )
        row = QHBoxLayout()
        row.setDirection(QHBoxLayout.Direction.RightToLeft)
        row.setSpacing(16)
        for style, title, value, subtitle, tooltip, stretch in cards:
            card = self._make_stat_card(
                style, title, _shekels(value), subtitle=subtitle, spacing=6, parent=parent
            )
            card.setToolTip(tooltip)
            row.addWidget(card, stretch)
        return row

    def on_route_activated(self) -> None:
        super().on_route_activated()
        self._rebuild()

    def _rebuild(self) -> None:
        self._load_and_refresh_accounts()
        if isinstance(self._content_col, QVBoxLayout):
            try:
                self.setUpdatesEnabled(False)
                self._clear_content_layout(self._content_col)
                self._build_content(self._content_col)
            finally:
                self.setUpdatesEnabled(True)
                self.update()
