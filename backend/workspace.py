from datetime import date
import json
from contextlib import contextmanager
from threading import RLock
from typing import Literal

from appwrite.exception import AppwriteException
from appwrite.id import ID
from appwrite.query import Query
from appwrite.services.tables_db import TablesDB
from fastapi import APIRouter, Depends, Query as Param
from pydantic import Field

from backend.config import DB, client, table
from backend.session import current
from backend.models import Input

router = APIRouter(prefix="/api")
writes = RLock()
LIMIT = 20


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def conflict(message):
    raise Problem(409, "conflict", message)


def missing():
    raise Problem(404, "missing", "Resource unavailable.")


def student(user=Depends(current)):
    if "admin" in user.labels:
        raise Problem(403, "forbidden", "Student workspace access required.")
    return Workspace(user.id, TablesDB(client()))


class Workspace:
    def __init__(self, owner, db):
        self.owner, self.db = owner, db

    @contextmanager
    def transaction(self):
        tx = self.db.create_transaction(ttl=300).id
        try:
            yield tx
        except Exception:
            self.db.update_transaction(tx, rollback=True)
            raise
        self.db.update_transaction(tx, commit=True)

    def get(self, name, uid):
        try:
            row = self.db.get_row(DB, table(name), uid)
        except AppwriteException as exc:
            if exc.code == 404:
                missing()
            raise
        if row.data.get("owner_id") != self.owner:
            missing()
        return row

    def rows(self, name, queries=(), total=False):
        return self.db.list_rows(DB, table(name), queries=[Query.equal("owner_id", self.owner), *queries], total=total)

    def create(self, name, data, uid=None, tx=None):
        return self.db.create_row(DB, table(name), uid or ID.unique(), {**data, "owner_id":self.owner}, permissions=[], transaction_id=tx)

    def update(self, name, uid, data):
        self.get(name, uid)
        return self.db.update_row(DB, table(name), uid, data)

    def page(self, name, queries, cursor=None):
        if cursor:
            self.get(name, cursor)
            queries.append(Query.cursor_after(cursor))
        result = self.rows(name, [*queries, Query.order_desc("$createdAt"), Query.order_desc("$id"), Query.limit(LIMIT+1)])
        return {"items":[public(r) for r in result.rows[:LIMIT]],
                "next_cursor":result.rows[LIMIT-1].id if len(result.rows)>LIMIT else None}

    def exists(self, name, **filters):
        return bool(self.rows(name, [*filters_for(**filters), Query.limit(1)]).rows)


def public(row):
    record = {"id":row.id, "created_at":row.createdat, **{k:v for k,v in row.data.items()
              if k not in ("owner_id","storage_file_id","demo")}}
    if "source_ids" in record:
        record["source_ids"] = json.loads(record["source_ids"] or "[]")
    return record


def filters_for(**values):
    return [Query.equal(k,v) for k,v in values.items() if v is not None]


def search(value, *fields):
    if not value:
        return []
    if len(value)>100:
        raise Problem(422,"search","Search is limited to 100 characters.")
    value = value.strip()
    if len(value)<3:
        raise Problem(422,"search","Enter three or more characters.")
    parts = [Query.search(key,value) for key in fields]
    return [Query.or_queries(parts) if len(parts)>1 else parts[0]]


class Subject(Input):
    name: str = Field(min_length=1,max_length=160)
    code: str = Field(default="",max_length=32)
    description: str = Field(default="",max_length=1000)
    status: Literal["active","archived"] = "active"
    model_config = {"extra":"forbid","str_strip_whitespace":True}


@router.get("/subjects")
def subjects(status: Literal["active","archived","all"]="active", q: str=Param("",max_length=100),
             start: date|None=None, end: date|None=None, cursor: str|None=None, ws=Depends(student)):
    queries = search(q,"name","description") + filters_for(status=None if status=="all" else status)
    if start and end and start>end:
        raise Problem(422,"dates","Start date must precede the end date.")
    if start:
        queries.append(Query.greater_than_equal("$createdAt",start.isoformat()+"T00:00:00.000Z"))
    if end:
        queries.append(Query.less_than_equal("$createdAt",end.isoformat()+"T23:59:59.999Z"))
    return ws.page("subjects",queries,cursor)


@router.post("/subjects",status_code=201)
def create_subject(data: Subject, ws=Depends(student)):
    return public(ws.create("subjects",data.model_dump()))


@router.get("/subjects/{uid}")
def subject(uid: str, ws=Depends(student)):
    row = ws.get("subjects",uid)
    related = {name:ws.page(name,filters_for(subject_id=uid)) for name in ("documents","examinations")}
    return {**public(row),**related}


@router.patch("/subjects/{uid}")
def edit_subject(uid: str, data: Subject, ws=Depends(student)):
    with writes:
        return public(ws.update("subjects",uid,data.model_dump()))


@router.delete("/subjects/{uid}")
def delete_subject(uid: str, ws=Depends(student)):
    with writes:
        ws.get("subjects",uid)
        dependencies = [name for name in ("documents","examinations") if ws.exists(name,subject_id=uid)]
        if dependencies:
            conflict("Remove related "+" and ".join(dependencies)+" first, or archive the subject.")
        ws.db.delete_row(DB,table("subjects"),uid)
        return {"message":"Subject deleted."}


@router.get("/dashboard")
def dashboard(ws=Depends(student)):
    result = {}
    for name, status, key in (("subjects","active","active_subjects"),("documents",None,"documents"),
                              ("examinations","draft","drafts"),("examinations","ready","ready")):
        batch = ws.rows(name,[*filters_for(status=status),Query.order_desc("$createdAt"),Query.order_desc("$id"),Query.limit(3)],total=True)
        result[key] = {"count":int(batch.total),"recent":[public(row) for row in batch.rows]}
    return result
