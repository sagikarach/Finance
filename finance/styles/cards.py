from __future__ import annotations


def load_cards_light_styles() -> str:
    return """
    QWidget#TotalsCard, QWidget#StatCard {
        background: #e8f3fd;
        border: 1px solid #c7dffe;
        border-radius: 12px;
    }
    /* Charts sit on the neutral card, like the dashboard's pastel cards. */
    QWidget#ChartCard {
        background: #ffffff;
        border: 1px solid #ecece2;
        border-radius: 12px;
    }
    /* כרטיסי סטטיסטיקה — עיצוב אחיד בסגנון "hero": כרטיס ניטרלי, כותרת
       קטנה ומעומעמת, וערך גדול הצבוע לפי המשמעות (ירוק=כסף, אדום=חוב וכו'). */
    QWidget#StatCardGreen, QWidget#StatCardRed,
    QWidget#StatCardPurple, QWidget#StatCardYellow {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
    }
    QWidget#StatCardGreen *, QWidget#StatCardRed *,
    QWidget#StatCardPurple *, QWidget#StatCardYellow * {
        background: transparent;
    }
    QWidget#StatCardGreen QLabel#StatTitle, QWidget#StatCardRed QLabel#StatTitle,
    QWidget#StatCardPurple QLabel#StatTitle, QWidget#StatCardYellow QLabel#StatTitle {
        font-size: 13px;
        font-weight: 600;
        color: #64748b;
    }
    QWidget#StatCardGreen QLabel#StatValueCard,
    QWidget#StatCardGreen QLabel#StatValueLarge { color: #15803d; }
    QWidget#StatCardRed QLabel#StatValueCard,
    QWidget#StatCardRed QLabel#StatValueLarge { color: #b91c1c; }
    QWidget#StatCardPurple QLabel#StatValueCard,
    QWidget#StatCardPurple QLabel#StatValueLarge { color: #6d28d9; }
    QWidget#StatCardYellow QLabel#StatValueCard,
    QWidget#StatCardYellow QLabel#StatValueLarge { color: #b45309; }
    QWidget#StatCardGreen QLabel#Subtitle, QWidget#StatCardRed QLabel#Subtitle,
    QWidget#StatCardPurple QLabel#Subtitle, QWidget#StatCardYellow QLabel#Subtitle {
        color: #94a3b8;
    }
    /* ── Pastel dashboard cards (mobile-theme redesign) ── */
    QWidget#DashHeroYellow {
        background: #f2d06b;
        border: none;
        border-radius: 22px;
    }
    QWidget#DashHeroYellow * { background: transparent; }
    QWidget#DashHeroYellow QLabel#StatTitle {
        font-size: 14px; font-weight: 700; color: #7a6420;
    }
    QWidget#DashHeroYellow QLabel#StatValueLarge {
        color: #2c2612; font-size: 40px; font-weight: 900;
    }
    QWidget#DashHeroYellow QLabel#StatSubtle {
        color: #8a7c52; font-size: 12px; font-weight: 700;
    }
    QWidget#DashCard, QWidget#DashCardGreen {
        background: #ffffff;
        border: 1px solid #ecece2;
        border-radius: 22px;
    }
    QWidget#DashCard *, QWidget#DashCardGreen * { background: transparent; }
    QWidget#DashCard QLabel#StatSubtle { font-size: 12px; font-weight: 600; color: #6b7280; }
    QWidget#DashCard QLabel#StatTitle, QWidget#DashCardGreen QLabel#StatTitle {
        font-size: 14px; font-weight: 700; color: #8b8e86;
    }
    QWidget#DashCard QLabel#StatValueLarge {
        color: #4b4980; font-size: 28px; font-weight: 900;
    }
    QWidget#DashCardGreen QLabel#StatValueLarge {
        color: #2f9e68; font-size: 28px; font-weight: 900;
    }
    QLabel#PanelSubtitle {
        color: #8b8e86; font-size: 12px; font-weight: 600; background: transparent;
    }
    QLabel#PanelTitle {
        color: #1e1e22; font-size: 15px; font-weight: 800; background: transparent;
    }
    /* Monthly-summary cards (income / expense / net) */
    QWidget#MonthIncomeCard { background: #eaf5ef; border: none; border-radius: 20px; }
    QWidget#MonthIncomeCard * { background: transparent; }
    QWidget#MonthIncomeCard QLabel#StatSubtle { font-size: 12px; font-weight: 600; color: #5b7a68; }
    QWidget#MonthIncomeCard QLabel#StatTitle,
    QWidget#MonthIncomeCard QLabel#Subtitle { font-size: 13px; font-weight: 700; color: #5b7a68; }
    QWidget#MonthIncomeCard QLabel#StatValueCard,
    QWidget#MonthIncomeCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; color: #2f9e68; }
    QWidget#MonthExpenseCard { background: #fbeae4; border: none; border-radius: 20px; }
    QWidget#MonthExpenseCard * { background: transparent; }
    QWidget#MonthExpenseCard QLabel#StatSubtle { font-size: 12px; font-weight: 600; color: #9a6a58; }
    QWidget#MonthExpenseCard QLabel#StatTitle,
    QWidget#MonthExpenseCard QLabel#Subtitle { font-size: 13px; font-weight: 700; color: #9a6a58; }
    QWidget#MonthExpenseCard QLabel#StatValueCard,
    QWidget#MonthExpenseCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; color: #d66a4e; }
    QWidget#MonthNetCard { background: #f2d06b; border: none; border-radius: 20px; }
    QWidget#MonthNetCard * { background: transparent; }
    QWidget#MonthNetCard QLabel#StatTitle,
    QWidget#MonthNetCard QLabel#Subtitle { font-size: 13px; font-weight: 700; color: #7a6420; }
    QWidget#MonthNetCard QLabel#StatValueCard,
    QWidget#MonthNetCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; color: #2c2612; }
    QWidget#MonthInfoCard { background: #ecebfb; border: none; border-radius: 20px; }
    QWidget#MonthInfoCard * { background: transparent; }
    QWidget#MonthInfoCard QLabel#StatTitle,
    QWidget#MonthInfoCard QLabel#Subtitle { font-size: 13px; font-weight: 700; color: #6a63a0; }
    QWidget#MonthInfoCard QLabel#StatValueCard,
    QWidget#MonthInfoCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; color: #4a3f9e; }
    QWidget#PageCard {
        background: transparent;
        border: none;
        border-radius: 16px;
    }
    QWidget#PageCard * {
        background: transparent;
    }
    QWidget#ContentPanel {
        background: #ffffff;
        border: 1px solid #ecece2;
        border-radius: 22px;
    }
    QWidget#ContentPanel * {
        background: transparent;
    }
    /* The category picker's popup is a child of its combo, so the
       "transparent inside cards" rules above would leave it see-through
       (showing the OS window colour). Same look as a normal dropdown list. */
    QFrame#CategoryPopup,
    QWidget#ContentPanel QFrame#CategoryPopup,
    QWidget#PageCard QFrame#CategoryPopup,
    QWidget#AssetTablePanel QFrame#CategoryPopup,
    QFrame#CategoryPopup QTreeWidget,
    QWidget#ContentPanel QFrame#CategoryPopup QTreeWidget,
    QWidget#PageCard QFrame#CategoryPopup QTreeWidget,
    QWidget#AssetTablePanel QFrame#CategoryPopup QTreeWidget {
        background: #ffffff;
        color: #0f172a;
        border: 1px solid #dcdad0;
        border-radius: 8px;
    }
    QWidget#AssetTablePanel {
        background: #ffffff;
        border: 1px solid #ecece2;
        border-top: none;
        border-top-left-radius: 0px;
        border-top-right-radius: 0px;
        border-bottom-left-radius: 16px;
        border-bottom-right-radius: 16px;
    }
    QWidget#AssetTablePanel * {
        background: transparent;
    }
    /* ───── כרטיסים רגועים (hero) + שורת caption + פירורי לחם + שורת ניווט ───── */
    QWidget#AssetHeroCard, QWidget#AssetHeroCardAccent {
        background: #ffffff;
        border: 1px solid #ecece2;
        border-radius: 18px;
    }
    QWidget#AssetHeroCardAccent {
        background: #faf6ea;
        border: 1px solid #ecdca8;
    }
    QWidget#AssetHeroCard *, QWidget#AssetHeroCardAccent * {
        background: transparent;
    }
    QLabel#AssetHeroTitle {
        font-size: 13px;
        font-weight: 600;
        color: #64748b;
        background: transparent;
    }
    QLabel#AssetHeroValue {
        font-size: 26px;
        font-weight: 800;
        color: #0f172a;
        background: transparent;
    }
    QLabel#AssetHeroValue[tone="accent"] { color: #2f9e68; }
    QLabel#AssetHeroValue[tone="pos"] { color: #2f9e68; }
    QLabel#AssetHeroValue[tone="neg"] { color: #d66a4e; }
    QLabel#AssetHeroSub {
        font-size: 12px;
        color: #64748b;
        background: transparent;
    }
    QProgressBar#AssetProgress {
        background: #eef1ea;
        border: none;
        border-radius: 5px;
        min-height: 8px;
        max-height: 8px;
        text-align: center;
    }
    QProgressBar#AssetProgress::chunk {
        background: #2f9e68;
        border-radius: 5px;
    }
    QLabel#AssetCaption {
        font-size: 13px;
        color: #64748b;
        background: transparent;
    }
    QLabel#AssetCaptionWarn {
        font-size: 13px;
        font-weight: 700;
        color: #c2410c;
        background: transparent;
    }
    QLabel#AssetCaptionSep {
        color: #cbd5e1;
        background: transparent;
    }
    QLabel#AssetBreadcrumb {
        font-size: 12px;
        color: #94a3b8;
        background: transparent;
    }
    QPushButton#AssetNavRow {
        text-align: right;
        background: #ffffff;
        border: 1px solid #ecece2;
        border-radius: 14px;
        padding: 12px 16px;
        font-size: 13px;
        font-weight: 600;
        color: #1e1e22;
    }
    QPushButton#AssetNavRow:hover {
        background: #f4f2ec;
        border: 1px solid #e0dcc8;
    }

    /* ───── events page: hero, budget bar, legend ───── */
    QLabel#EventName { font-size: 23px; font-weight: 800; color: #1e1e22; }
    QLabel#EventBadge { font-size: 12px; font-weight: 800; padding: 4px 12px;
                        border-radius: 999px; background: #eef1ea; color: #5b5f57; }
    QLabel#PlanBadge { font-size: 12px; font-weight: 800; padding: 4px 12px;
                       border-radius: 999px; background: #ecebfb; color: #4a3f9e; }
    QLabel#MetaDot { color: #cfcdc2; font-size: 13px; }
    QWidget#PayoffStrip { background: #eaf5ef; border: 1px solid #cfe6da;
                          border-radius: 16px; }
    QWidget#PayoffStrip * { background: transparent; }
    QLabel#PayoffIcon { font-size: 17px; }
    QLabel#PayoffText { font-size: 14px; color: #245a41; }
    QLabel#PayoffText b { color: #173f2d; }
    QProgressBar#EquityBar { background: #e9a491; border: none; border-radius: 8px;
                             min-height: 16px; max-height: 16px; }
    QProgressBar#EquityBar::chunk { border-radius: 8px;
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                                    stop:0 #8FBF9F, stop:1 #2f9e68); }
    QWidget#AllInStrip { background: #f2d06b; border: none; border-radius: 20px; }
    QWidget#AllInStrip * { background: transparent; }
    QLabel#AllInKey { font-size: 14px; font-weight: 800; color: #7a6420; }
    QLabel#AllInSub { font-size: 12px; color: #8a7c52; }
    QLabel#AllInVal { font-size: 26px; font-weight: 900; color: #2c2612; }
    QFrame#DetailTile { background: #ffffff; border: 1px solid #ecece2;
                        border-radius: 16px; }
    QFrame#DetailTile * { background: transparent; }
    QFrame#DetailTile:hover { background: #faf9f4; }
    QLabel#TileName { font-size: 15px; font-weight: 800; color: #1e1e22; }
    QLabel#TileSub { font-size: 12.5px; color: #6b6f66; }
    QLabel#TileChev { font-size: 18px; color: #b4b8ae; }
    QLabel#BudgetRemain { font-size: 14px; font-weight: 800; color: #2f9e68; }
    QLabel#TickLabel { font-size: 12px; color: #a8aca1; }
    QProgressBar#BudgetBar { background: #eef1ea; border: none; border-radius: 7px;
                             min-height: 14px; max-height: 14px; }
    QProgressBar#BudgetBar::chunk { border-radius: 7px; background: #2f9e68; }
    QLabel#LegendName { font-size: 14px; font-weight: 700; color: #1e1e22; }
    QLabel#LegendVal { font-size: 13px; font-weight: 700; color: #6b6f66; }
    QToolButton#HeroAddButton {
        background: #2f9e68; border: none; border-radius: 12px;
        min-width: 38px; min-height: 38px; color: #ffffff;
    }
    QToolButton#HeroAddButton:hover { background: #2a8f5e; }
    """


def _redesign_card_metrics() -> str:
    """Size-only rules (font size/weight, padding, heights) for the pastel
    redesign cards, which are only fully styled in the light theme. Without
    them the dark theme falls back to the generic 56px ``StatValueLarge`` rule,
    the dashboard cards' minimum width grows and the main window widens."""
    return """
    QWidget#DashHeroYellow QLabel#StatTitle { font-size: 14px; font-weight: 700; }
    QWidget#DashHeroYellow QLabel#StatValueLarge { font-size: 40px; font-weight: 900; }
    QWidget#DashHeroYellow QLabel#StatSubtle { font-size: 12px; font-weight: 700; }
    QWidget#DashCard QLabel#StatTitle, QWidget#DashCardGreen QLabel#StatTitle {
        font-size: 14px; font-weight: 700;
    }
    QWidget#DashCard QLabel#StatValueLarge { font-size: 28px; font-weight: 900; }
    QWidget#DashCardGreen QLabel#StatValueLarge { font-size: 28px; font-weight: 900; }
    QLabel#PanelSubtitle { font-size: 12px; font-weight: 600; }
    QLabel#PanelTitle { font-size: 15px; font-weight: 800; }
    QWidget#MonthIncomeCard QLabel#StatTitle,
    QWidget#MonthIncomeCard QLabel#Subtitle { font-size: 13px; font-weight: 700; }
    QWidget#MonthIncomeCard QLabel#StatValueCard,
    QWidget#MonthIncomeCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; }
    QWidget#MonthExpenseCard QLabel#StatTitle,
    QWidget#MonthExpenseCard QLabel#Subtitle { font-size: 13px; font-weight: 700; }
    QWidget#MonthExpenseCard QLabel#StatValueCard,
    QWidget#MonthExpenseCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; }
    QWidget#MonthNetCard QLabel#StatTitle,
    QWidget#MonthNetCard QLabel#Subtitle { font-size: 13px; font-weight: 700; }
    QWidget#MonthNetCard QLabel#StatValueCard,
    QWidget#MonthNetCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; }
    QWidget#MonthInfoCard QLabel#StatTitle,
    QWidget#MonthInfoCard QLabel#Subtitle { font-size: 13px; font-weight: 700; }
    QWidget#MonthInfoCard QLabel#StatValueCard,
    QWidget#MonthInfoCard QLabel#StatValueLarge { font-size: 26px; font-weight: 900; }
    QLabel#EventName { font-size: 23px; font-weight: 800; }
    QLabel#EventBadge { font-size: 12px; font-weight: 800; padding: 4px 12px; }
    QLabel#PlanBadge { font-size: 12px; font-weight: 800; padding: 4px 12px; }
    QLabel#MetaDot { font-size: 13px; }
    QLabel#PayoffIcon { font-size: 17px; }
    QLabel#PayoffText { font-size: 14px; }
    QProgressBar#EquityBar { min-height: 16px; max-height: 16px; }
    QLabel#AllInKey { font-size: 14px; font-weight: 800; }
    QLabel#AllInSub { font-size: 12px; }
    QLabel#AllInVal { font-size: 26px; font-weight: 900; }
    QLabel#TileName { font-size: 15px; font-weight: 800; }
    QLabel#TileSub { font-size: 12.5px; }
    QLabel#TileChev { font-size: 18px; }
    QLabel#BudgetRemain { font-size: 14px; font-weight: 800; }
    QLabel#TickLabel { font-size: 12px; }
    QProgressBar#BudgetBar { min-height: 14px; max-height: 14px; }
    QLabel#LegendName { font-size: 14px; font-weight: 700; }
    QLabel#LegendVal { font-size: 13px; font-weight: 700; }
    QToolButton#HeroAddButton { min-width: 38px; min-height: 38px; }
    """


def _redesign_cards_dark() -> str:
    """Dark versions of the pastel redesign cards: a deep tint of the same
    hue as the light card, with light text in that hue. (Before, these cards
    lost their background in dark mode but kept the light theme's dark text,
    which disappeared on navy.)"""
    return """
    QWidget#DashHeroYellow { background: #2a2515; border: 1px solid #3a3320;
                             border-radius: 22px; }
    QWidget#DashHeroYellow * { background: transparent; }
    QWidget#DashHeroYellow QLabel#StatTitle { color: #e8c766; }
    QWidget#DashHeroYellow QLabel#StatValueLarge { color: #fdf6dc; }
    QWidget#DashHeroYellow QLabel#StatSubtle { color: #b8a46a; }
    QWidget#DashCard, QWidget#DashCardGreen { background: #111827;
        border: 1px solid #1e293b; border-radius: 22px; }
    QWidget#DashCard *, QWidget#DashCardGreen * { background: transparent; }
    QWidget#DashCard QLabel#StatTitle, QWidget#DashCardGreen QLabel#StatTitle,
    QWidget#DashCard QLabel#StatSubtle { color: #9ca3af; }
    QWidget#DashCard QLabel#StatValueLarge { color: #cfcbf7; }
    QWidget#DashCardGreen QLabel#StatValueLarge { color: #5fc28c; }
    QLabel#PanelSubtitle { color: #9ca3af; background: transparent; }
    QLabel#PanelTitle { color: #e5e7eb; background: transparent; }
    QWidget#MonthIncomeCard { background: #14241c; border: 1px solid #1f3a2c; border-radius: 20px; }
    QWidget#MonthIncomeCard * { background: transparent; }
    QWidget#MonthIncomeCard QLabel#StatTitle, QWidget#MonthIncomeCard QLabel#StatSubtle,
    QWidget#MonthIncomeCard QLabel#Subtitle { color: #8fbf9f; }
    QWidget#MonthIncomeCard QLabel#StatValueCard,
    QWidget#MonthIncomeCard QLabel#StatValueLarge { color: #5fc28c; }
    QWidget#MonthExpenseCard { background: #2a1c18; border: 1px solid #3d2822; border-radius: 20px; }
    QWidget#MonthExpenseCard * { background: transparent; }
    QWidget#MonthExpenseCard QLabel#StatSubtle,
    QWidget#MonthExpenseCard QLabel#StatTitle, QWidget#MonthExpenseCard QLabel#Subtitle { color: #d9a08f; }
    QWidget#MonthExpenseCard QLabel#StatValueCard,
    QWidget#MonthExpenseCard QLabel#StatValueLarge { color: #e9a491; }
    QWidget#MonthNetCard { background: #2a2515; border: 1px solid #3a3320; border-radius: 20px; }
    QWidget#MonthNetCard * { background: transparent; }
    QWidget#MonthNetCard QLabel#StatTitle, QWidget#MonthNetCard QLabel#Subtitle { color: #e8c766; }
    QWidget#MonthNetCard QLabel#StatValueCard,
    QWidget#MonthNetCard QLabel#StatValueLarge { color: #fdf6dc; }
    QWidget#MonthInfoCard { background: #1d1c33; border: 1px solid #2c2a4a; border-radius: 20px; }
    QWidget#MonthInfoCard * { background: transparent; }
    QWidget#MonthInfoCard QLabel#StatTitle, QWidget#MonthInfoCard QLabel#Subtitle { color: #b9b6f0; }
    QWidget#MonthInfoCard QLabel#StatValueCard,
    QWidget#MonthInfoCard QLabel#StatValueLarge { color: #cfcbf7; }
    QWidget#ChartCard { background: #111827; border: 1px solid #1e293b; border-radius: 12px; }
    QWidget#TotalsCard, QWidget#StatCard { background: #111827; border: 1px solid #1e293b;
                                           border-radius: 12px; }
    QLabel#EventName { color: #e5e7eb; }
    QLabel#EventBadge { border-radius: 999px; background: #1f2a22; color: #8fbf9f; }
    QLabel#PlanBadge { border-radius: 999px; background: #1d1c33; color: #b9b6f0; }
    QLabel#MetaDot { color: #4b5563; }
    QWidget#PayoffStrip { background: #14241c; border: 1px solid #1f3a2c; border-radius: 16px; }
    QWidget#PayoffStrip * { background: transparent; }
    QLabel#PayoffText { color: #a7d3b8; }
    QLabel#PayoffText b { color: #d1f0dc; }
    QProgressBar#EquityBar { background: #6b3a2d; border: none; border-radius: 8px; }
    QProgressBar#EquityBar::chunk { border-radius: 8px;
        background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #3f7a58, stop:1 #5fc28c); }
    QWidget#AllInStrip { background: #2a2515; border: 1px solid #3a3320; border-radius: 20px; }
    QWidget#AllInStrip * { background: transparent; }
    QLabel#AllInKey { color: #e8c766; }
    QLabel#AllInSub { color: #b8a46a; }
    QLabel#AllInVal { color: #fdf6dc; }
    QFrame#DetailTile { background: #111827; border: 1px solid #1e293b; border-radius: 16px; }
    QFrame#DetailTile * { background: transparent; }
    QFrame#DetailTile:hover { background: #1a2233; }
    QLabel#TileName { color: #e5e7eb; }
    QLabel#TileSub { color: #9ca3af; }
    QLabel#TileChev { color: #6b7280; }
    QLabel#BudgetRemain { color: #5fc28c; }
    QLabel#TickLabel { color: #6b7280; }
    QProgressBar#BudgetBar { background: #1e293b; border: none; border-radius: 7px; }
    QProgressBar#BudgetBar::chunk { border-radius: 7px; background: #5fc28c; }
    QLabel#LegendName { color: #e5e7eb; }
    QLabel#LegendVal { color: #9ca3af; }
    """


def load_cards_dark_styles() -> str:
    return _redesign_card_metrics() + _redesign_cards_dark() + """
    QWidget#StatCardGreen, QWidget#StatCardRed,
    QWidget#StatCardPurple, QWidget#StatCardYellow {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 14px;
    }
    QWidget#StatCardGreen *, QWidget#StatCardRed *,
    QWidget#StatCardPurple *, QWidget#StatCardYellow * {
        background: transparent;
    }
    QWidget#StatCardGreen QLabel#StatTitle, QWidget#StatCardRed QLabel#StatTitle,
    QWidget#StatCardPurple QLabel#StatTitle, QWidget#StatCardYellow QLabel#StatTitle {
        font-size: 13px;
        font-weight: 600;
        color: #94a3b8;
    }
    QWidget#StatCardGreen QLabel#StatValueCard,
    QWidget#StatCardGreen QLabel#StatValueLarge { color: #4ade80; }
    QWidget#StatCardRed QLabel#StatValueCard,
    QWidget#StatCardRed QLabel#StatValueLarge { color: #f87171; }
    QWidget#StatCardPurple QLabel#StatValueCard,
    QWidget#StatCardPurple QLabel#StatValueLarge { color: #a78bfa; }
    QWidget#StatCardYellow QLabel#StatValueCard,
    QWidget#StatCardYellow QLabel#StatValueLarge { color: #fbbf24; }
    QWidget#StatCardGreen QLabel#Subtitle, QWidget#StatCardRed QLabel#Subtitle,
    QWidget#StatCardPurple QLabel#Subtitle, QWidget#StatCardYellow QLabel#Subtitle {
        color: #64748b;
    }
    QWidget#ContentPanel {
        background: #111827;
        border: 1px solid #1e293b;
        border-radius: 14px;
    }
    QWidget#ContentPanel * {
        background: transparent;
    }
    QFrame#CategoryPopup,
    QWidget#ContentPanel QFrame#CategoryPopup,
    QWidget#PageCard QFrame#CategoryPopup,
    QWidget#AssetTablePanel QFrame#CategoryPopup,
    QFrame#CategoryPopup QTreeWidget,
    QWidget#ContentPanel QFrame#CategoryPopup QTreeWidget,
    QWidget#PageCard QFrame#CategoryPopup QTreeWidget,
    QWidget#AssetTablePanel QFrame#CategoryPopup QTreeWidget {
        background: #0f172a;
        color: #e5e7eb;
        border: 1px solid #1e3a5f;
        border-radius: 8px;
    }
    QWidget#AssetTablePanel {
        background: #111827;
        border: 1px solid #1e293b;
        border-top: none;
        border-top-left-radius: 0px;
        border-top-right-radius: 0px;
        border-bottom-left-radius: 14px;
        border-bottom-right-radius: 14px;
    }
    QWidget#AssetTablePanel * {
        background: transparent;
    }
    /* ───── כרטיסים רגועים (hero) + שורת caption + פירורי לחם + שורת ניווט ───── */
    QWidget#AssetHeroCard, QWidget#AssetHeroCardAccent {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 14px;
    }
    QWidget#AssetHeroCardAccent {
        background: #1e293b;
        border: 1px solid #3b82f6;
    }
    QWidget#AssetHeroCard *, QWidget#AssetHeroCardAccent * {
        background: transparent;
    }
    QLabel#AssetHeroTitle {
        font-size: 13px;
        font-weight: 600;
        color: #94a3b8;
        background: transparent;
    }
    QLabel#AssetHeroValue {
        font-size: 26px;
        font-weight: 800;
        color: #f1f5f9;
        background: transparent;
    }
    QLabel#AssetHeroValue[tone="accent"] { color: #60a5fa; }
    QLabel#AssetHeroValue[tone="pos"] { color: #4ade80; }
    QLabel#AssetHeroValue[tone="neg"] { color: #f87171; }
    QLabel#AssetHeroSub {
        font-size: 12px;
        color: #94a3b8;
        background: transparent;
    }
    QProgressBar#AssetProgress {
        background: #0f1620;
        border: none;
        border-radius: 5px;
        min-height: 8px;
        max-height: 8px;
        text-align: center;
    }
    QProgressBar#AssetProgress::chunk {
        background: #3b82f6;
        border-radius: 5px;
    }
    QLabel#AssetCaption {
        font-size: 13px;
        color: #94a3b8;
        background: transparent;
    }
    QLabel#AssetCaptionWarn {
        font-size: 13px;
        font-weight: 700;
        color: #fb923c;
        background: transparent;
    }
    QLabel#AssetCaptionSep {
        color: #475569;
        background: transparent;
    }
    QLabel#AssetBreadcrumb {
        font-size: 12px;
        color: #64748b;
        background: transparent;
    }
    QPushButton#AssetNavRow {
        text-align: right;
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 12px 16px;
        font-size: 13px;
        font-weight: 600;
        color: #f1f5f9;
    }
    QPushButton#AssetNavRow:hover {
        background: #243044;
        border: 1px solid #3b82f6;
    }
    """
