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
        self, guardian_name: str, parent_name: str, phone: str, lang: Lang, email: str = ""
    ) -> tuple[str, Family]:
        token = secrets.token_urlsafe(24)
        parent = Parent(
            name=parent_name, phone=phone, lang=lang, guard_token=secrets.token_urlsafe(24)
        )
        family = Family(
            guardian=Guardian(name=guardian_name, email=email),
            parents=[parent],
            link_code=secrets.token_urlsafe(9),
        )
        self.save(family)
        self._store.put("access", "all", _hash(token), {"family": family.id})
        if email:
            self._store.put("email", "all", _hash(email), {"family": family.id})
        self._store.put("link", "all", family.link_code, {"family": family.id, "role": "guardian"})
        self._allow(family, parent)
        return token, family

    def _new_code(self, family: Family, role: str) -> str:
        code = secrets.token_urlsafe(9)
        self._store.put("link", "all", code, {"family": family.id, "role": role})
        return code

    def set_backup(self, family: Family, name: str, email: str) -> None:
        """A different person has to link their own chat, so the old chat and code are dropped."""
        old = family.backup
        same = bool(old and name == old.name and email == old.email)
        if not same:
            family.backup = Guardian(name=name, email=email) if name else None
        if not same or not family.backup_code:
            used, family.backup_code = family.backup_code, ""
            if family.backup:
                family.backup_code = self._new_code(family, "backup")
            if used:
                self._store.delete("link", "all", used)
        self.save(family)

    def issue_token(self, family: Family) -> str:
        """A new sign-in for the family page, after the email code was right."""
        token = secrets.token_urlsafe(24)
        self._store.put("access", "all", _hash(token), {"family": family.id})
        return token

    def by_email(self, email: str) -> Family | None:
        entry = self._store.get("email", "all", _hash(email))
        return self.get(entry["family"]) if entry else None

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

    def link_chat(self, code: str, chat_id: str) -> Family | None:
        """Each code belongs to one person and works once. The family page then shows a new one."""
        entry = self._store.get("link", "all", code)
        family = self.get(entry["family"]) if entry else None
        if family is None:
            return None
        role = entry.get("role", "guardian")
        person = family.backup if role == "backup" else family.guardian
        if person is None:
            return None
        self._store.delete("link", "all", code)
        person.telegram_chat_id = chat_id
        if role == "backup":
            family.backup_code = self._new_code(family, role)
        else:
            family.link_code = self._new_code(family, role)
        self.save(family)
        return family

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
        # Parents' links go first so nothing new arrives. The child's link goes last, so if
        # this fails halfway they can still open the page and delete again.
        for parent in family.parents:
            self._store.delete("access", "all", _hash(parent.guard_token))
        for code in filter(None, (family.link_code, family.backup_code)):
            self._store.delete("link", "all", code)
        for kind in KINDS:
            while docs := self._store.list(kind.__name__, family.id):
                for doc in docs:
                    self._store.delete(kind.__name__, family.id, doc["id"])
        if family.guardian.email:
            self._store.delete("email", "all", _hash(family.guardian.email))
        self._store.delete("family", "all", family.id)
        self._store.delete("access", "all", _hash(token))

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
