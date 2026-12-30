"""A category dropdown whose list is a collapsible tree.

It stays a normal ``QComboBox`` for everything else (items, data, current
index, ``activated``), so existing code keeps working; only the popup differs:
each parent category is one row with an expand arrow, and its subcategories are
shown only after the user presses the arrow. Clicking a parent's name selects
the parent itself (a parent-only category is valid). Items that are not in the
hierarchy (custom names, "add new…" entries) are listed as top-level rows.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..models.category_tree import CategoryTree, active_tree
from ..qt import (
    QApplication,
    QComboBox,
    QFrame,
    QIcon,
    QPixmap,
    QSize,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    Qt,
)
from ..utils.safe import QT_ERRORS

_INDEX_ROLE = Qt.ItemDataRole.UserRole + 1
_ARROW_PX = 14


def _is_dark() -> bool:
    app = QApplication.instance()
    try:
        return str(app.property("theme") or "light") == "dark" if app else False
    except QT_ERRORS:
        return False


def _icon(name: str) -> Any:
    from ..utils.icons import make_icon

    # rendered at 2x so it stays crisp on Retina screens
    return make_icon(name, size=_ARROW_PX * 2, is_dark=_is_dark())


def _blank_icon() -> Any:
    pm = QPixmap(_ARROW_PX * 2, _ARROW_PX * 2)
    pm.fill(Qt.GlobalColor.transparent)
    return QIcon(pm)


class _CategoryTree(QTreeWidget):
    """Tree with our own always-visible chevron (macOS hides native tree
    arrows until hover). Clicking the chevron toggles the category; clicking
    the name selects it."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._closed_icon = _icon(
            "disclosure_left" if self.layoutDirection() == Qt.LayoutDirection.RightToLeft
            or (parent is not None and parent.layoutDirection() == Qt.LayoutDirection.RightToLeft)
            else "disclosure_right"
        )
        self._open_icon = _icon("disclosure_down")
        self._toggled_on_press = False
        self.itemExpanded.connect(lambda it: it.setIcon(0, self._open_icon))
        self.itemCollapsed.connect(lambda it: it.setIcon(0, self._closed_icon))

    def decorate(self, item: Any) -> None:
        item.setIcon(0, self._open_icon if item.isExpanded() else self._closed_icon)

    def _on_arrow(self, item: Any, x: int) -> bool:
        if item is None or item.childCount() == 0:
            return False
        rect = self.visualItemRect(item)
        zone = _ARROW_PX + 14
        if self.layoutDirection() == Qt.LayoutDirection.RightToLeft:
            return x >= rect.right() - zone
        return x <= rect.left() + zone

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802 (Qt naming)
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        item = self.itemAt(pos)
        if self._on_arrow(item, pos.x()):
            item.setExpanded(not item.isExpanded())
            self._toggled_on_press = True
            event.accept()
            return
        self._toggled_on_press = False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802 (Qt naming)
        if self._toggled_on_press:
            self._toggled_on_press = False
            event.accept()
            return
        super().mouseReleaseEvent(event)


class CategoryComboBox(QComboBox):
    def __init__(self, parent: Any = None, *, hierarchical: bool = True) -> None:
        super().__init__(parent)
        self._hierarchical = hierarchical
        self._popup: Optional[Any] = None
        self.tree_widget: Optional[Any] = None  # the open popup's tree (tests)

    def set_hierarchical(self, hierarchical: bool) -> None:
        self._hierarchical = hierarchical

    # ── popup ──
    def showPopup(self) -> None:  # noqa: N802 (Qt naming)
        tree = active_tree() if self._hierarchical else None
        if not tree or not self._any_in_tree(tree):
            super().showPopup()
            return
        self.hidePopup()
        popup = QFrame(self, Qt.WindowType.Popup)
        popup.setObjectName("CategoryPopup")
        try:
            # Only the stylesheet's rounded panel is painted — no dark square
            # window corners around it.
            popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            popup.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        except QT_ERRORS:
            pass
        try:
            popup.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        except QT_ERRORS:
            pass
        lay = QVBoxLayout(popup)
        lay.setContentsMargins(4, 4, 4, 4)
        tw = _CategoryTree(popup)
        tw.setHeaderHidden(True)
        tw.setRootIsDecorated(False)  # we draw our own chevrons (always visible)
        tw.setExpandsOnDoubleClick(False)  # only the arrow expands
        tw.setIndentation(22)
        tw.setIconSize(QSize(_ARROW_PX, _ARROW_PX))
        tw.setStyleSheet("QTreeWidget::item { padding: 5px 4px; }")
        try:
            tw.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        except QT_ERRORS:
            pass
        self._build_items(tw, tree)
        tw.itemClicked.connect(lambda item, _col: self._choose(item))
        tw.itemActivated.connect(lambda item, _col: self._choose(item))
        lay.addWidget(tw)

        rows = tw.topLevelItemCount()
        row_h = max(26, tw.sizeHintForRow(0) if rows else 26)
        popup.resize(max(self.width(), 260), min(420, rows * row_h + 16))
        popup.move(self.mapToGlobal(self.rect().bottomLeft()))
        self._popup = popup
        self.tree_widget = tw
        popup.show()
        tw.setFocus()

    def hidePopup(self) -> None:  # noqa: N802 (Qt naming)
        if self._popup is not None:
            try:
                self._popup.close()
                self._popup.deleteLater()
            except QT_ERRORS:
                pass
            self._popup = None
            self.tree_widget = None
        super().hidePopup()

    # ── helpers ──
    def _any_in_tree(self, tree: CategoryTree) -> bool:
        return any(
            isinstance(self.itemData(i), str) and tree.by_name(self.itemData(i)) is not None
            for i in range(self.count())
        )

    def _build_items(self, tw: Any, tree: CategoryTree) -> None:
        parents: Dict[str, Any] = {}
        current = self.currentIndex()
        current_item = None
        for i in range(self.count()):
            data = self.itemData(i)
            name = data if isinstance(data, str) else None
            node = tree.by_name(name) if name else None
            label = node.name if node is not None else self.itemText(i).strip()
            parent_node = tree.parent_of(node.name) if node is not None else None
            if parent_node is not None and parent_node.name in parents:
                item = QTreeWidgetItem(parents[parent_node.name], [label])
            else:
                item = QTreeWidgetItem(tw, [label])
                if node is not None and not node.parent_id:
                    parents[node.name] = item
                    if tree.is_parent(node.name):
                        font = item.font(0)
                        font.setBold(True)
                        item.setFont(0, font)
            item.setData(0, _INDEX_ROLE, i)
            if item.parent() is None:
                # chevron later if it gets children; blank keeps names aligned
                item.setIcon(0, _blank_icon())
            if i == current:
                current_item = item
        for item in parents.values():
            if item.childCount():
                tw.decorate(item)
        if current_item is not None:
            # Highlight the current choice without expanding anything: a
            # selected subcategory is shown through its (collapsed) parent.
            shown = current_item.parent() or current_item
            tw.setCurrentItem(shown)

    def _choose(self, item: Any) -> None:
        try:
            index = int(item.data(0, _INDEX_ROLE))
        except (TypeError, ValueError):
            return
        self.hidePopup()
        self.setCurrentIndex(index)
        self.activated.emit(index)


# ── shared helpers for every category selector ──────────────────────────

PATH_SEP = " / "
NO_CATEGORY_LABEL = "(ללא קטגוריה)"


def category_label(name: str, tree: Optional[CategoryTree] = None) -> str:
    """Display path for a stored category name: "מזון / סופר ומכולת" for a
    subcategory, the name itself otherwise (custom / unknown names unchanged)."""
    name = str(name or "").strip()
    t = active_tree() if tree is None else tree
    parent = t.parent_of(name) if (t and name) else None
    return f"{parent.name}{PATH_SEP}{name}" if parent is not None else name


def fill_category_combo(
    combo: Any,
    names: List[str],
    current: str,
    *,
    tree: Optional[CategoryTree] = None,
    extra_items: Optional[List[tuple]] = None,
) -> None:
    """Fill ``combo`` with ``names`` (label = full path, data = the stored name)
    and select ``current``. A current value outside the list — a custom name,
    a retired or unknown legacy value, or no category at all — is kept as its
    own item so opening and saving never changes it silently. Retired names
    are not offered otherwise. ``extra_items`` are appended as (label, data)."""
    t = active_tree() if tree is None else tree
    current = str(current or "").strip()
    try:
        combo.blockSignals(True)
    except QT_ERRORS:
        pass
    combo.clear()
    seen: set = set()
    for n in names:
        n = str(n or "").strip()
        if not n or n in seen:
            continue
        if t and n in t.legacy_aliases and t.by_name(n) is None and n != current:
            continue
        seen.add(n)
        combo.addItem(category_label(n, t), n)
    if current not in seen:
        combo.addItem(category_label(current, t) if current else NO_CATEGORY_LABEL, current)
    for label, data in extra_items or []:
        combo.addItem(label, data)
    idx = combo.findData(current)
    combo.setCurrentIndex(idx if idx >= 0 else 0)
    try:
        combo.blockSignals(False)
    except QT_ERRORS:
        pass


def category_value(combo: Any) -> str:
    """The stored category name of a combo filled by :func:`fill_category_combo`
    (its item data); falls back to the visible text for plain combos."""
    try:
        data = combo.currentData()
    except QT_ERRORS:
        data = None
    if isinstance(data, str):
        return data.strip()
    try:
        return str(combo.currentText() or "").strip()
    except QT_ERRORS:
        return ""


def make_category_combo(
    parent: Any,
    names: List[str],
    current: str,
    *,
    is_income: bool = False,
    tree: Optional[CategoryTree] = None,
) -> "CategoryComboBox":
    combo = CategoryComboBox(parent, hierarchical=not is_income)
    fill_category_combo(combo, names, current, tree=None if is_income else tree)
    return combo


class CategoryChecklist(QTreeWidget):
    """Several categories at once (e.g. the categories counted for a car):
    the hierarchy with a checkbox per category. Checking a parent selects the
    parent itself — expenses filed on the parent only — never its
    subcategories implicitly. Names outside the hierarchy that are already
    selected (custom / unknown) are listed too, so they are kept."""

    def __init__(
        self,
        parent: Any = None,
        *,
        tree: Optional[CategoryTree] = None,
        extra_names: Optional[List[str]] = None,
        checked: Optional[List[str]] = None,
        expanded: Optional[List[str]] = None,
    ) -> None:
        super().__init__(parent)
        t = active_tree() if tree is None else tree
        self.setHeaderHidden(True)
        self.setIndentation(22)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setObjectName("CategoryChecklist")
        chosen = [str(x).strip() for x in (checked or []) if str(x).strip()]
        self._items: Dict[str, Any] = {}
        flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable

        def add(name: str, parent_item: Any = None) -> Any:
            item = QTreeWidgetItem(parent_item or self, [name])
            item.setFlags(flags)
            item.setData(0, _INDEX_ROLE, name)
            item.setCheckState(
                0, Qt.CheckState.Checked if name in chosen else Qt.CheckState.Unchecked
            )
            self._items[name] = item
            return item

        if t:
            for node in t.nodes:
                if node.parent_id or t.is_unclassified(node.name):
                    continue
                top = add(node.name)
                children = t.children_of(node.name)
                if children:
                    font = top.font(0)
                    font.setBold(True)
                    top.setFont(0, font)
                    for child in children:
                        add(child.name, top)
                    top.setExpanded(
                        node.name in (expanded or [])
                        or any(c.name in chosen for c in children)
                    )
        for name in list(extra_names or []) + chosen:
            if name not in self._items and not (t and t.by_name(name)):
                add(name)

    def checked_names(self) -> List[str]:
        out: List[str] = []
        for name, item in self._items.items():
            if item.checkState(0) == Qt.CheckState.Checked:
                out.append(name)
        return out

    def set_checked(self, name: str, on: bool) -> None:
        item = self._items.get(name)
        if item is not None:
            item.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
