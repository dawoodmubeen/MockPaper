import json
from copy import deepcopy
from types import SimpleNamespace as Obj

import pytest
from appwrite.exception import AppwriteException
from fastapi.testclient import TestClient

from backend.main import app, current
from backend import workspace


class Memory:
    def __init__(self):
        self.data = {}
        self.staged = None

    def create_transaction(self, **kw):
        self.staged = deepcopy(self.data)
        return Obj(id="tx")

    def update_transaction(self, uid, commit=False, rollback=False):
        if commit:
            self.data = self.staged
        self.staged = None

    def records(self, name, tx=None):
        return (self.staged if tx else self.data).setdefault(name, {})

    def create_row(self, db, name, uid, data, permissions=None, transaction_id=None):
        row = Obj(id=uid, createdat="2026-01-01T00:00:00Z", data=deepcopy(data), permissions=permissions)
        self.records(name,transaction_id)[uid] = row
        return row

    def get_row(self, db, name, uid, **kw):
        try:
            return self.records(name)[uid]
        except KeyError:
            raise AppwriteException("missing",404)

    def update_row(self, db, name, uid, data, transaction_id=None):
        row = self.records(name,transaction_id)[uid]
        row.data.update(data)
        return row

    def delete_row(self, db, name, uid, transaction_id=None):
        del self.records(name,transaction_id)[uid]

    def list_rows(self, db, name, queries, total=False, **kw):
        rows = list(self.records(name).values())
        limit = 25
        def match(row, query):
            method = query["method"]
            if method=="or":
                return any(match(row, part) for part in query["values"])
            field = query["attribute"]
            value = row.id if field=="$id" else row.createdat if field=="$createdAt" else row.data.get(field)
            if method=="equal":
                return value in query["values"]
            if method=="search":
                return query["values"][0].lower() in value.lower()
            if method=="greaterThanEqual":
                return value>=query["values"][0]
            if method=="lessThanEqual":
                return value<=query["values"][0]
            raise AssertionError(method)
        for query in map(json.loads,queries):
            method = query["method"]
            if method=="limit":
                limit=query["values"][0]
            elif method=="cursorAfter":
                rows=rows[next(i for i,r in enumerate(rows) if r.id==query["values"][0])+1:]
            elif method=="orderAsc":
                rows.sort(key=lambda r:r.data.get(query["attribute"],0))
            elif not method.startswith("order"):
                rows=[row for row in rows if match(row,query)]
        return Obj(rows=rows[:limit],total=len(rows))


@pytest.fixture
def env(monkeypatch):
    db=Memory()
    actor=Obj(id="first",labels=[])
    monkeypatch.setattr(workspace,"client",lambda:None)
    monkeypatch.setattr(workspace,"TablesDB",lambda _:db)
    app.dependency_overrides[current]=lambda:actor
    with TestClient(app,headers={"Origin":workspace_origin(),"X-MockPaper":"1"}) as browser:
        yield browser,db,actor
    app.dependency_overrides.clear()


def workspace_origin():
    from backend.main import ORIGIN
    return ORIGIN


def test_subjects(env):
    browser,db,actor=env
    path="/api/subjects"
    for bad in ({"name":" "},{"name":"Systems","owner_id":"other"},{"name":"A","status":"deleted"}):
        assert browser.post(path,json=bad).status_code==422
    row=browser.post(path,json={"name":" Operating Systems ","code":"CS","description":"Scheduling"}).json()
    assert row["name"]=="Operating Systems"
    ref=path+"/"+row["id"]
    assert browser.get(ref).json()["name"]==row["name"]
    assert browser.get("/api/dashboard").json()["active_subjects"]["count"]==1
    assert browser.get(path+"?q=Scheduling&status=active&start=2025-01-01&end=2026-12-31").json()["items"]==[row]
    actor.id="other"
    assert browser.get(ref).status_code==404
    assert browser.delete(ref).status_code==404
    assert not browser.get(path).json()["items"]
    actor.id="first"
    assert browser.patch(ref,json={"name":"Systems","status":"archived"}).status_code==200
    assert not browser.get(path).json()["items"]
    db.create_row("db","documents","doc",dict(owner_id="first",subject_id=row["id"]))
    assert browser.delete(ref).status_code==409
    db.delete_row("db","documents","doc")
    assert browser.delete(ref).status_code==200


def test_pagination(env):
    browser,db,actor=env
    for i in range(22):
        db.create_row("db","subjects",str(i),dict(name="Physics",owner_id="first",status="active"))
    first=browser.get("/api/subjects").json()
    assert len(first["items"])==20
    assert len(browser.get("/api/subjects?cursor="+first["next_cursor"]).json()["items"])==2
    actor.labels=["admin"]
    assert browser.get("/api/subjects").status_code==403
