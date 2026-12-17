"""Small document store with two backends that behave the same: SQLite and DynamoDB."""

import json
import sqlite3
import threading
import time
from typing import Protocol

from beta_contracts import Model


class Store(Protocol):
    def put(self, kind: str, owner: str, key: str, doc: Model | dict, *, days: int = 0) -> None: ...
    def get(self, kind: str, owner: str, key: str) -> dict | None: ...
    def list(self, kind: str, owner: str, limit: int = 50) -> list[dict]: ...
    def delete(self, kind: str, owner: str, key: str) -> None: ...


def _dump(doc: Model | dict) -> str:
    return doc.model_dump_json() if isinstance(doc, Model) else json.dumps(doc)


def _expiry(days: int) -> int:
    return int(time.time()) + days * 86_400 if days else 0


class SqliteStore:
    def __init__(self, path: str) -> None:
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        # Routes run on several threads and one SQLite connection can only serve one at a time.
        self._lock = threading.Lock()
        self._run("pragma journal_mode=wal")
        self._run(
            "create table if not exists docs (kind text, owner text, key text, doc text,"
            " added real, expires integer, primary key (kind, owner, key))"
        )

    def _run(self, sql: str, values: tuple = ()) -> list[tuple]:
        with self._lock:
            return self._db.execute(sql, values).fetchall()

    def put(self, kind, owner, key, doc, *, days=0):
        self._run(
            "insert into docs values (?, ?, ?, ?, ?, ?) on conflict (kind, owner, key)"
            " do update set doc = excluded.doc, expires = excluded.expires",
            (kind, owner, key, _dump(doc), time.time(), _expiry(days)),
        )

    def get(self, kind, owner, key):
        rows = self._run(
            "select doc from docs where kind = ? and owner = ? and key = ?"
            " and (expires = 0 or expires > ?)",
            (kind, owner, key, time.time()),
        )
        return json.loads(rows[0][0]) if rows else None

    def list(self, kind, owner, limit=50):
        self._run("delete from docs where expires > 0 and expires <= ?", (time.time(),))
        rows = self._run(
            "select doc from docs where kind = ? and owner = ? order by added desc limit ?",
            (kind, owner, limit),
        )
        return [json.loads(row[0]) for row in rows]

    def delete(self, kind, owner, key):
        self._run("delete from docs where kind = ? and owner = ? and key = ?", (kind, owner, key))


class DynamoStore:
    """One table. pk = KIND#owner, sk = key. DynamoDB removes expired rows through its TTL."""

    def __init__(self, table: str, region: str) -> None:
        import boto3

        self._table = boto3.resource("dynamodb", region_name=region).Table(table)

    @staticmethod
    def _key(kind: str, owner: str, key: str) -> dict:
        return {"pk": f"{kind}#{owner}", "sk": key}

    def put(self, kind, owner, key, doc, *, days=0):
        values = {":d": _dump(doc), ":now": int(time.time() * 1000)}
        change = "set doc = :d, added = if_not_exists(added, :now)"
        if days:
            values[":e"] = _expiry(days)
            change += ", expires = :e"
        self._table.update_item(
            Key=self._key(kind, owner, key),
            UpdateExpression=change,
            ExpressionAttributeValues=values,
        )

    def get(self, kind, owner, key):
        item = self._table.get_item(Key=self._key(kind, owner, key), ConsistentRead=True).get(
            "Item"
        )
        return json.loads(item["doc"]) if item and not self._expired(item) else None

    def list(self, kind, owner, limit=50):
        from boto3.dynamodb.conditions import Key

        items, start = [], {}
        while True:
            page = self._table.query(
                KeyConditionExpression=Key("pk").eq(f"{kind}#{owner}"), **start
            )
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                break
            start = {"ExclusiveStartKey": page["LastEvaluatedKey"]}
        fresh = sorted(
            (i for i in items if not self._expired(i)), key=lambda i: i["added"], reverse=True
        )
        return [json.loads(i["doc"]) for i in fresh[:limit]]

    def delete(self, kind, owner, key):
        self._table.delete_item(Key=self._key(kind, owner, key))

    @staticmethod
    def _expired(item: dict) -> bool:
        return 0 < item.get("expires", 0) <= time.time()


def make_store(settings) -> Store:
    if settings.store == "dynamodb":
        return DynamoStore(settings.table, settings.region)
    return SqliteStore(settings.sqlite_path)
