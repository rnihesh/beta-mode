"""Families, their access links and their history."""

import hashlib
import secrets
from dataclasses import dataclass

from beta_contracts import (
    Alert,
    CallRecord,
    Complaint,
    DrillInvite,
    DrillReport,
    Family,
    Guardian,
    Lang,
    MessageCheck,
    Parent,
    Timeline,
)

from .store import Store

type Item = CallRecord | MessageCheck | DrillReport | Alert | DrillInvite | Complaint
KINDS = (CallRecord, MessageCheck, DrillReport, Alert, DrillInvite, Complaint)


@dataclass(frozen=True)
class Access:
    family: Family
    parent: Parent | None  # set when the link belongs to a parent


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Families:
    """Access is by secret link. Only hashes of the child's link are stored."""

    def __init__(self, store: Store, keep_days: int) -> None:
        self._store = store
        self._days = keep_days

    def create(
        self, guardian_name: str, parent_name: str, phone: str, lang: Lang
    ) -> tuple[str, Family]:
        token = secrets.token_urlsafe(24)
        parent = Parent(
            name=parent_name, phone=phone, lang=lang, guard_token=secrets.token_urlsafe(24)
        )
        family = Family(
            guardian=Guardian(name=guardian_name),
            parents=[parent],
            link_code=secrets.token_urlsafe(9),
        )
        self.save(family)
        self._store.put("access", "all", _hash(token), {"family": family.id})
        self._store.put("link", "all", family.link_code, {"family": family.id})
        self._allow(family, parent)
        return token, family

    def _allow(self, family: Family, parent: Parent) -> None:
        self._store.put(
            "access", "all", _hash(parent.guard_token), {"family": family.id, "parent": parent.id}
        )

    def add_parent(self, family: Family, name: str, phone: str, lang: Lang) -> Family:
        parent = Parent(name=name, phone=phone, lang=lang, guard_token=secrets.token_urlsafe(24))
        family.parents.append(parent)
        self.save(family)
        self._allow(family, parent)
        return family

    def save(self, family: Family) -> None:
        self._store.put("family", "all", family.id, family)

    def get(self, family_id: str) -> Family | None:
        doc = self._store.get("family", "all", family_id)
        return Family.model_validate(doc) if doc else None

    def by_token(self, token: str) -> Access | None:
        entry = self._store.get("access", "all", _hash(token))
        family = self.get(entry["family"]) if entry else None
        if family is None:
            return None
        parent = next((p for p in family.parents if p.id == entry.get("parent")), None)
        if entry.get("parent") and parent is None:
            return None
        return Access(family, parent)

    def by_link_code(self, code: str) -> Family | None:
        entry = self._store.get("link", "all", code)
        return self.get(entry["family"]) if entry else None

    def record(self, family_id: str, item: Item) -> None:
        self._store.put(type(item).__name__, family_id, item.id, item, days=self._days)

    def find[T: (Alert, CallRecord, MessageCheck, DrillReport, DrillInvite)](
        self, kind: type[T], family_id: str, item_id: str
    ) -> T | None:
        doc = self._store.get(kind.__name__, family_id, item_id)
        return kind.model_validate(doc) if doc else None

    def forget(self, family_id: str, item_id: str) -> None:
        for kind in KINDS:
            self._store.delete(kind.__name__, family_id, item_id)
        for kind, link in (("Alert", "source_id"), ("Complaint", "item_id")):
            for doc in self._store.list(kind, family_id):
                if doc[link] == item_id:
                    self._store.delete(kind, family_id, doc["id"])

    def forget_family(self, family: Family, token: str) -> None:
        for kind in KINDS:
            while docs := self._store.list(kind.__name__, family.id):
                for doc in docs:
                    self._store.delete(kind.__name__, family.id, doc["id"])
        for secret in (token, *(p.guard_token for p in family.parents)):
            self._store.delete("access", "all", _hash(secret))
        self._store.delete("link", "all", family.link_code)
        self._store.delete("family", "all", family.id)

    def timeline(self, family: Family) -> Timeline:
        def load(kind):
            return [kind.model_validate(d) for d in self._store.list(kind.__name__, family.id)]

        return Timeline(
            family=family,
            alerts=load(Alert),
            calls=load(CallRecord),
            checks=load(MessageCheck),
            drills=load(DrillReport),
            invites=load(DrillInvite),
            complaints=load(Complaint),
        )
