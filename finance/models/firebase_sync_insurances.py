"""Firebase sync of insurance policies (``workspaces/{wid}/insurances``).

Local changes are recorded in a pending file and uploaded by the next explicit
Sync; pulling is remote-wins for everything that is not pending. Only pending
policies are uploaded, so a device with old data neither overwrites a newer
edit nor revives a policy deleted elsewhere.

The pending file is separate from ``SyncState`` on purpose: a running sync holds
that state in memory and writes all of it back when it ends, which would drop a
change the user makes meanwhile.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, Iterable

from .firebase_client import FirestoreClient
from ..utils.logging_setup import get_logger
from ..utils.safe import swallow

_log = get_logger("models")
_LOCK = threading.Lock()

UPSERT = "upsert"
DELETE = "delete"


def _pending_path(key: str) -> Path:
    from ..utils.app_paths import account_firebase_dir

    return account_firebase_dir() / f"insurances_pending_{key}.json"


def _read(key: str) -> Dict[str, str]:
    path = _pending_path(key)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        _log.warning("could not read %s: %s", path, exc)
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): v for k, v in raw.items() if v in (UPSERT, DELETE)}


def _write(key: str, pending: Dict[str, str]) -> None:
    from ..data.json_io import atomic_write_json

    atomic_write_json(_pending_path(key), pending)


def pending_changes(key: str) -> Dict[str, str]:
    """``{policy id: "upsert" | "delete"}`` not uploaded yet."""
    with _LOCK:
        return _read(key) if key else {}


def mark_pending(*, key: str, insurance_ids: Iterable[str], change: str) -> None:
    ids = [str(x) for x in insurance_ids if str(x).strip()]
    if not key or not ids:
        return
    with _LOCK:
        _write(key, {**_read(key), **{i: change for i in ids}})


def push_pending_insurances(*, writer: Any, key: str) -> int:
    """Upload the pending changes. Returns how many were uploaded."""
    from ..data.insurance_provider import JsonFileInsuranceProvider

    # Take the pending changes first: an edit made while uploading is then
    # recorded as a new one instead of being cleared with the old.
    with _LOCK:
        pending = _read(key) if key else {}
        if not pending:
            return 0
        _write(key, {})

    failed: Dict[str, str] = {}
    pushed = 0
    try:
        local = {p.id: p for p in JsonFileInsuranceProvider().list_insurances()}
        for iid, change in pending.items():
            try:
                if change == DELETE:
                    writer.delete_insurance(insurance_id=iid)
                elif iid in local:
                    writer.upsert_insurance(local[iid])
                else:
                    continue
                pushed += 1
            except Exception as exc:  # noqa: BLE001
                _log.debug("push_pending_insurances: %s", exc)
                failed[iid] = change
    finally:
        if failed:
            with _LOCK:
                _write(key, {**failed, **_read(key)})  # a newer change wins
    return pushed


def pull_insurances_to_local_cache(
    *, fs: FirestoreClient, workspace_id: str, id_token: str
) -> None:
    workspace_id = str(workspace_id or "").strip()
    if not workspace_id:
        return
    with swallow(msg="pull_insurances_to_local_cache"):
        from ..data.insurance_provider import (
            JsonFileInsuranceProvider,
            deserialize_insurance,
        )

        docs = fs.list_collection(
            collection_path=f"workspaces/{workspace_id}/insurances",
            id_token=id_token,
        )
        provider = JsonFileInsuranceProvider()
        # Read after the (slow) download, so changes made meanwhile count.
        skip = pending_changes(workspace_id)
        local_by_id = {p.id: p for p in provider.list_insurances()}
        for d in docs:
            with swallow(msg="pull_insurances_to_local_cache"):
                doc_id, parsed = fs.parse_any_doc(d)
                iid = str(parsed.get("id") or doc_id).strip()
                if not iid or iid in skip:
                    continue
                if bool(parsed.get("deleted", False)):
                    local_by_id.pop(iid, None)
                    continue
                insurance = deserialize_insurance({**parsed, "id": iid})
                if insurance is not None:
                    local_by_id[iid] = insurance
        provider.save_insurances(list(local_by_id.values()))
