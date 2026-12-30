"""Insurance policies: cost from linked expenses, link rules, persistence, sync."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from finance.data.insurance_provider import (
    JsonFileInsuranceProvider,
    deserialize_insurance,
    serialize_insurance,
)
from finance.models import firebase_sync_insurances as sync
from finance.models import insurance_service as svc_mod
from finance.models.bank_movement import BankMovement, MovementType
from finance.models.firebase_client import FirestoreClient, _fs_value
from finance.models.insurance import (
    Insurance,
    InsuranceKind,
    PremiumFrequency,
    assign_movements,
    common_description,
    summarize,
    with_links,
)
from finance.models.insurance_service import InsuranceService


def mv(mid, amount, day, desc="הראל ביטוח", **kw):
    return BankMovement(id=mid, amount=amount, date=day, account_name="בנק", category="ביטוח",
                        type=MovementType.MONTHLY, description=desc, **kw)


YEARLY = PremiumFrequency.YEARLY


# ── cost ──
def test_cost_without_expenses_uses_the_typed_premium():
    c = Insurance(premium=1200, frequency=YEARLY).cost([])
    assert (c.monthly, c.yearly, c.is_actual) == (100.0, 1200.0, False)
    assert Insurance(premium=80).cost([]).yearly == 960.0


def test_monthly_cost_is_the_average_of_linked_expenses():
    c = Insurance(premium=999).cost([mv("b", -120, "2026-02-01"), mv("a", -100, "2026-01-01")])
    assert (c.monthly, c.yearly, c.total_paid, c.is_actual) == (110.0, 1320.0, 220.0, True)
    assert c.last_payment.id == "b"


def test_yearly_cost_is_one_cycle_even_when_renewed_a_few_days_early():
    c = Insurance(frequency=YEARLY).cost([mv("a", -2000, "2025-01-15"), mv("b", -2400, "2026-01-10")])
    assert c.yearly == 2400.0 and c.monthly == 200.0 and c.total_paid == 4400.0


def test_yearly_premium_split_into_charges_is_summed():
    rows = [mv(str(i), -300, f"2026-{i:02d}-05") for i in range(1, 11)]
    assert Insurance(frequency=YEARLY).cost(rows).yearly == 3000.0


def test_days_to_renewal():
    today = date(2026, 1, 1)
    assert Insurance(renewal_date="2026-01-31").days_to_renewal(today) == 30
    assert Insurance(renewal_date="2025-12-31").days_to_renewal(today) == -1
    assert Insurance().days_to_renewal(today) is None


# ── links ──
def _ids(assigned, pid):
    return [m.id for m in assigned[pid]]


def test_each_expense_belongs_to_one_policy():
    a = Insurance(id="a", vendor_query="הראל")
    b = Insurance(id="b", vendor_query="הראל בריאות")
    c = Insurance(id="c", linked_movement_ids=["m3"])
    out = assign_movements([a, b, c], [
        mv("m1", -10, "2026-01-01", "הראל רכב"),
        mv("m2", -20, "2026-01-02", "הראל בריאות"),  # the more specific text wins
        mv("m3", -30, "2026-01-03", "הראל בריאות"),  # a picked link beats both
    ])
    assert (_ids(out, "a"), _ids(out, "b"), _ids(out, "c")) == (["m1"], ["m2"], ["m3"])


def test_income_and_transfers_are_never_linked():
    p = Insurance(id="a", vendor_query="הראל", linked_movement_ids=["in", "tr"])
    out = assign_movements([p], [mv("in", 50, "2026-01-01"),
                                 mv("tr", -50, "2026-01-01", is_transfer=True)])
    assert out["a"] == []


def test_unlink_survives_the_search_text_and_can_be_undone():
    p = Insurance(id="a", vendor_query="הראל")
    rows = [mv("m1", -10, "2026-01-01")]
    off = with_links(p, unlink=["m1"])
    assert assign_movements([off], rows)["a"] == []
    on = with_links(off, link=["m1"])
    assert _ids(assign_movements([on], rows), "a") == ["m1"]
    assert on.excluded_movement_ids == []


def test_common_description():
    assert common_description([mv("1", -1, "2026-01-01"), mv("2", -1, "2026-02-01")]) == "הראל ביטוח"
    assert common_description([mv("1", -1, "2026-01-01"), mv("2", -1, "2026-02-01", "אחר")]) == ""
    assert common_description([]) == ""


def test_summary_skips_archived_costs_but_counts_what_they_cost_this_year():
    active = Insurance(id="a", premium=100)
    old = Insurance(id="b", archived=True, linked_movement_ids=["x", "y"])
    assigned = assign_movements([active, old], [mv("x", -70, "2026-01-01"), mv("y", -70, "2025-12-01")])
    s = summarize([active, old], assigned, date(2026, 6, 1))
    assert (s.monthly, s.yearly, s.paid_this_year, s.count) == (100.0, 1200.0, 70.0, 1)


# ── persistence + service ──
FULL = Insurance(id="p1", name="מקיף", kind=InsuranceKind.CAR, provider="הראל", policy_number="7",
                 premium=2400.5, frequency=YEARLY, renewal_date="2026-05-01", vendor_query="הראל",
                 linked_movement_ids=["m1"], excluded_movement_ids=["m2"], notes="הערה", archived=True)


def test_json_round_trip_and_bad_rows(tmp_path):
    prov = JsonFileInsuranceProvider(tmp_path / "i.json")
    prov.save_insurances([FULL])
    assert prov.list_insurances() == [FULL]
    assert deserialize_insurance("x") is None
    assert deserialize_insurance({"premium": "abc"}) is None
    assert deserialize_insurance({"id": "q", "kind": "?"}).kind == InsuranceKind.OTHER


class Movements:
    def __init__(self, rows):
        self.rows = rows

    def list_movements(self):
        return self.rows


class History:
    def __init__(self):
        self.names = []

    def add_action(self, entry):
        self.names.append(entry.action.action_name)


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "insurances.json"
    monkeypatch.setattr(sync, "_pending_path", lambda key: tmp_path / f"pending_{key}.json")
    monkeypatch.setattr(svc_mod, "_sync_key", lambda: "W")
    monkeypatch.setattr("finance.data.insurance_provider.JsonFileInsuranceProvider",
                        lambda *a: JsonFileInsuranceProvider(path))
    return path


def _service(path, rows=()):
    return InsuranceService(insurances_provider=JsonFileInsuranceProvider(path),
                            movements_provider=Movements(list(rows)), history_provider=History())


def test_linking_moves_an_expense_between_policies(env):
    s = _service(env, [mv("m1", -10, "2026-01-01")])
    s.upsert_insurance(Insurance(id="a", name="א"))
    s.upsert_insurance(Insurance(id="b", name="ב"))
    s.update_links("a", link=["m1"])
    s.update_links("b", link=["m1"])
    out = s.assigned_expenses()
    assert (_ids(out, "a"), _ids(out, "b")) == ([], ["m1"])


def test_history_and_pending_changes(env):
    s = _service(env)
    p = Insurance(id="a", name="א")
    s.upsert_insurance(p)
    s.upsert_insurance(replace(p, name="ב"))
    assert sync.pending_changes("W") == {"a": "upsert"}
    s.delete_insurance("a")
    assert s.list_insurances() == [] and sync.pending_changes("W") == {"a": "delete"}
    assert s._history_provider.names == ["add_insurance", "edit_insurance", "delete_insurance"]


# ── sync ──
class Remote:
    """Both the Firestore client and the workspace writer."""

    def __init__(self):
        self.docs = {}
        self.fail = set()
        self.on_write = None

    def _put(self, iid, fields):
        if iid in self.fail:
            raise OSError("offline")
        self.docs.setdefault(iid, {}).update(fields)
        if self.on_write:
            self.on_write()

    def upsert_insurance(self, p):
        self._put(p.id, {**serialize_insurance(p), "deleted": False})

    def delete_insurance(self, *, insurance_id):
        self._put(insurance_id, {"id": insurance_id, "deleted": True})

    def list_collection(self, *, collection_path, id_token):
        assert collection_path == "workspaces/W/insurances"
        return [{"name": f"p/documents/{collection_path}/{i}",
                 "fields": {k: _fs_value(v) for k, v in d.items()}} for i, d in self.docs.items()]

    def parse_any_doc(self, doc):
        return FirestoreClient(project_id="t").parse_any_doc(doc)


def _pull(remote):
    sync.pull_insurances_to_local_cache(fs=remote, workspace_id="W", id_token="t")


def test_push_then_pull_on_another_device(env):
    remote = Remote()
    s = _service(env)
    s.upsert_insurance(FULL)
    assert sync.push_pending_insurances(writer=remote, key="W") == 1
    assert sync.pending_changes("W") == {}
    env.unlink()
    _pull(remote)
    assert s.list_insurances() == [FULL]


def test_pull_keeps_unpushed_edits_and_deletes(env):
    remote = Remote()
    remote.upsert_insurance(Insurance(id="a", name="ישן"))
    remote.upsert_insurance(Insurance(id="b", name="ב"))
    _pull(remote)
    s = _service(env)
    s.upsert_insurance(Insurance(id="a", name="חדש"))
    s.delete_insurance("b")
    _pull(remote)
    assert [p.name for p in s.list_insurances()] == ["חדש"]


def test_only_changed_policies_are_pushed_so_a_remote_delete_sticks(env):
    remote = Remote()
    remote.upsert_insurance(Insurance(id="a", name="א"))
    _pull(remote)
    remote.delete_insurance(insurance_id="a")  # another device
    assert sync.push_pending_insurances(writer=remote, key="W") == 0
    _pull(remote)
    assert _service(env).list_insurances() == []


def test_failed_push_and_edit_during_push_stay_pending(env):
    remote = Remote()
    s = _service(env)
    s.upsert_insurance(Insurance(id="a", name="א"))
    s.upsert_insurance(Insurance(id="b", name="ב"))
    remote.fail = {"b"}
    remote.on_write = lambda: s.upsert_insurance(Insurance(id="a", name="עריכה"))
    assert sync.push_pending_insurances(writer=remote, key="W") == 1
    assert sync.pending_changes("W") == {"a": "upsert", "b": "upsert"}


def test_writer_patches_the_insurances_collection(monkeypatch):
    from finance.models.firebase_workspace_writer import FirebaseWorkspaceWriter as W

    calls = []
    fake = type("Fs", (), {"patch_document_fields": lambda self, **kw: calls.append(kw)})()
    session = type("S", (), {"project_id": "p", "id_token": "t"})()
    monkeypatch.setattr(W, "_load_session_refresh_if_needed", lambda self: session)
    monkeypatch.setattr(W, "_ensure_workspace", lambda self, s: "W")
    monkeypatch.setattr(W, "_fs", lambda self, pid: fake)
    writer = W.__new__(W)
    writer.upsert_insurance(FULL)
    writer.delete_insurance(insurance_id="p1")
    assert {c["document_path"] for c in calls} == {"workspaces/W/insurances/p1"}
    assert [c["fields"]["deleted"] for c in calls] == [False, True]
