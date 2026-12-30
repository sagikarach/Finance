from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from ..models.insurance import (
    Insurance,
    InsuranceKind,
    PremiumFrequency,
    generate_insurance_id,
)
from .json_io import atomic_write_json, read_json_list, workspace_json_path
from ..utils.enums import coerce_enum
from ..utils.logging_setup import get_logger
from ..utils.safe import PARSE_ERRORS

_log = get_logger("data")


class InsuranceProvider(ABC):
    @abstractmethod
    def list_insurances(self) -> List[Insurance]:
        raise NotImplementedError

    @abstractmethod
    def save_insurances(self, insurances: List[Insurance]) -> None:
        raise NotImplementedError


def serialize_insurance(p: Insurance) -> Dict[str, Any]:
    """The JSON shape, used both locally and in Firestore."""
    return {
        "id": str(p.id),
        "name": str(p.name or ""),
        "kind": str(p.kind.value),
        "provider": str(p.provider or ""),
        "policy_number": str(p.policy_number or ""),
        "premium": float(p.premium or 0.0),
        "frequency": str(p.frequency.value),
        "renewal_date": str(p.renewal_date or ""),
        "vendor_query": str(p.vendor_query or ""),
        "linked_movement_ids": [str(x) for x in p.linked_movement_ids],
        "excluded_movement_ids": [str(x) for x in p.excluded_movement_ids],
        "notes": str(p.notes or ""),
        "archived": bool(p.archived),
    }


def _ids(raw: Any) -> List[str]:
    if not isinstance(raw, list):
        return []
    return [str(x) for x in raw if str(x or "").strip()]


def deserialize_insurance(item: Any) -> Optional[Insurance]:
    if not isinstance(item, dict):
        return None
    try:
        return Insurance(
            id=str(item.get("id", "") or "").strip() or generate_insurance_id(),
            name=str(item.get("name", "") or ""),
            kind=coerce_enum(InsuranceKind, item.get("kind"), InsuranceKind.OTHER),
            provider=str(item.get("provider", "") or ""),
            policy_number=str(item.get("policy_number", "") or ""),
            premium=float(item.get("premium", 0.0) or 0.0),
            frequency=coerce_enum(
                PremiumFrequency, item.get("frequency"), PremiumFrequency.MONTHLY
            ),
            renewal_date=str(item.get("renewal_date", "") or ""),
            vendor_query=str(item.get("vendor_query", "") or ""),
            linked_movement_ids=_ids(item.get("linked_movement_ids")),
            excluded_movement_ids=_ids(item.get("excluded_movement_ids")),
            notes=str(item.get("notes", "") or ""),
            archived=bool(item.get("archived", False)),
        )
    except PARSE_ERRORS as exc:
        _log.debug("skipping malformed insurance: %s", exc)
        return None


class JsonFileInsuranceProvider(InsuranceProvider):
    def __init__(self, path: Optional[Union[str, Path]] = None) -> None:
        self._explicit_path: Optional[Path] = Path(path) if path else None

    def _get_path(self) -> Path:
        return workspace_json_path("insurances", self._explicit_path)

    def list_insurances(self) -> List[Insurance]:
        return read_json_list(self._get_path(), deserialize_insurance)

    def save_insurances(self, insurances: List[Insurance]) -> None:
        atomic_write_json(self._get_path(), [serialize_insurance(p) for p in insurances])
