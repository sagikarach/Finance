from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from ..data.action_history_provider import (
    ActionHistoryProvider,
    JsonFileActionHistoryProvider,
)
from ..data.bank_movement_provider import (
    BankMovementProvider,
    JsonFileBankMovementProvider,
)
from ..data.insurance_provider import InsuranceProvider, JsonFileInsuranceProvider
from .action_history import (
    Action,
    ActionHistory,
    AddInsuranceAction,
    DeleteInsuranceAction,
    EditInsuranceAction,
    generate_action_id,
    get_current_timestamp,
)
from .bank_movement import BankMovement
from .firebase_sync_insurances import DELETE, UPSERT, mark_pending
from .insurance import Insurance, assign_movements, is_linkable, with_links
from ..utils.safe import swallow


def _sync_key() -> str:
    from .firebase_session import current_firebase_uid, current_firebase_workspace_id

    return (current_firebase_workspace_id() or current_firebase_uid() or "").strip()


class InsuranceService:
    """Insurance policies and their links to expenses.

    Changes are stored locally and flagged as pending; the next explicit Sync
    uploads them (see ``FirebaseMovementsSyncService``).
    """

    def __init__(
        self,
        *,
        insurances_provider: Optional[InsuranceProvider] = None,
        movements_provider: Optional[BankMovementProvider] = None,
        history_provider: Optional[ActionHistoryProvider] = None,
    ) -> None:
        self._provider = insurances_provider or JsonFileInsuranceProvider()
        self._movements_provider = movements_provider or JsonFileBankMovementProvider()
        self._history_provider = history_provider or JsonFileActionHistoryProvider()

    def list_insurances(self) -> List[Insurance]:
        return sorted(self._provider.list_insurances(), key=lambda p: (p.archived, p.name))

    def list_expenses(self) -> List[BankMovement]:
        """Every expense that can be linked, newest first."""
        rows = [m for m in self._movements_provider.list_movements() if is_linkable(m)]
        rows.sort(key=lambda m: str(m.date), reverse=True)
        return rows

    def assigned_expenses(self) -> Dict[str, List[BankMovement]]:
        """Each policy's linked expenses, by policy id."""
        return assign_movements(
            self.list_insurances(), self._movements_provider.list_movements()
        )

    def upsert_insurance(self, insurance: Insurance) -> None:
        old = self._find(insurance.id)
        self._save_changed([insurance])
        action: Action
        if old is None:
            action = AddInsuranceAction(
                action_name="add_insurance",
                insurance_id=insurance.id,
                insurance_name=insurance.name,
                premium=float(insurance.premium),
            )
        else:
            action = EditInsuranceAction(
                action_name="edit_insurance",
                insurance_id=insurance.id,
                insurance_name=insurance.name,
                old_name=old.name if old.name != insurance.name else None,
            )
        self._log_action(action)

    def delete_insurance(self, insurance_id: str) -> None:
        """Delete the policy. Its expenses are not touched."""
        old = self._find(insurance_id)
        if old is None:
            return
        self._provider.save_insurances(
            [p for p in self._provider.list_insurances() if p.id != old.id]
        )
        with swallow(msg="pending delete in delete_insurance"):
            mark_pending(key=_sync_key(), insurance_ids=[old.id], change=DELETE)
        self._log_action(
            DeleteInsuranceAction(
                action_name="delete_insurance",
                insurance_id=old.id,
                insurance_name=old.name,
            )
        )

    def update_links(
        self, insurance_id: str, *, link: Iterable[str] = (), unlink: Iterable[str] = ()
    ) -> None:
        """Link / unlink expenses. Linking one that was picked for another
        policy moves it here."""
        link = [str(x) for x in link]
        unlink = [str(x) for x in unlink]
        if self._find(insurance_id) is None or not (link or unlink):
            return
        changed: List[Insurance] = []
        for p in self._provider.list_insurances():
            if p.id == insurance_id:
                changed.append(with_links(p, link=link, unlink=unlink))
            else:
                moved = [x for x in p.linked_movement_ids if x in link]
                if moved:
                    changed.append(with_links(p, unlink=moved))
        self._save_changed(changed)

    def _find(self, insurance_id: str) -> Optional[Insurance]:
        for p in self._provider.list_insurances():
            if p.id == insurance_id:
                return p
        return None

    def _save_changed(self, changed: List[Insurance]) -> None:
        by_id = {p.id: p for p in self._provider.list_insurances()}
        by_id.update({p.id: p for p in changed})
        self._provider.save_insurances(list(by_id.values()))
        with swallow(msg="pending upsert in insurance service"):
            mark_pending(
                key=_sync_key(), insurance_ids=[p.id for p in changed], change=UPSERT
            )

    def _log_action(self, action: Action) -> None:
        with swallow(msg="history in insurance service"):
            self._history_provider.add_action(
                ActionHistory(
                    id=generate_action_id(),
                    timestamp=get_current_timestamp(),
                    action=action,
                )
            )
