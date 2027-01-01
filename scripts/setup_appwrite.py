from time import monotonic, sleep

from appwrite.exception import AppwriteException
from appwrite.services.tables_db import TablesDB

from backend.config import DB, client, table, BUCKET
from appwrite.services.storage import Storage
from scripts.schema import TABLES, INDEXES


def ensure(read, create):
    try:
        return read()
    except AppwriteException as exc:
        if exc.code != 404:
            raise
    create()
    return read()


def ready(read, create, expected, column=None):
    item = ensure(read, create)
    deadline = monotonic() + 90
    while getattr(item.status, "value", item.status) in ("processing", "pending"):
        if monotonic() > deadline:
            raise RuntimeError("Schema timeout")
        sleep(2)
        item = read()
    if column and type(item).__name__.lower() != "column" + column:
        raise RuntimeError("Wrong column type: " + item.key)
    if getattr(item.status, "value", item.status) != "available" or any(getattr(item, k, None) != v for k, v in expected.items()):
        raise RuntimeError("Incompatible definition: " + item.key)


def setup(db):
    ids = [table(name) for name in TABLES]
    if len(set(ids)) != len(ids) or not all(ids):
        raise RuntimeError("Invalid table IDs")
    database = ensure(lambda: db.get(DB), lambda: db.create(DB, "MockPaper"))
    deadline = monotonic() + 90
    while database.status and database.status.value == "provisioning":
        if monotonic() > deadline:
            raise RuntimeError("Database provisioning timed out")
        sleep(2)
        database = db.get(DB)
    if not database.enabled or (database.status and database.status.value != "ready"):
        raise RuntimeError("Database disabled")
    for name, fields in TABLES.items():
        ref = (DB, table(name))
        owner_read = name == "users"
        resource = ensure(lambda: db.get_table(*ref),
                          lambda: db.create_table(*ref, name, permissions=[], row_security=owner_read))
        if resource.permissions or resource.rowsecurity != owner_read or not resource.enabled:
            raise RuntimeError("Unsafe table: " + name)
        for field, spec in fields.items():
            key = field.rstrip("?")
            required = key == field
            kind = {bool:"boolean", int:"integer", float:"float", "datetime":"datetime", "text":"text"}.get(spec, "varchar")
            extra = {"size": spec} if kind == "varchar" else {}
            create = getattr(db, "create_" + kind + "_column")
            ready(lambda: db.get_column(*ref, key),
                  lambda: create(*ref, key, required=required, **extra),
                  dict(required=required, array=False, **extra), kind)
        for columns in INDEXES.get(name, []):
            key = "by_" + "_".join(columns)
            kind = "unique" if name in ("answers", "results") else "key"
            if name in ("document_pages","file_cleanup","question_marking"):
                kind = "unique"
            if columns in (("name",), ("description",), ("title",)):
                kind = "fulltext"
            ready(lambda: db.get_index(*ref, key),
                  lambda: db.create_index(*ref, key, kind, list(columns)),
                  dict(type=kind, columns=list(columns)))
        print(name, "ready")


def bucket(storage):
    resource = ensure(lambda: storage.get_bucket(BUCKET), lambda: storage.create_bucket(
        BUCKET, "MockPaper PDFs", permissions=[], file_security=False, maximum_file_size=5000000,
        allowed_file_extensions=["pdf"], encryption=True, antivirus=True, transformations=False))
    if (resource.permissions or resource.filesecurity or not resource.enabled or
            resource.allowedfileextensions != ["pdf"] or resource.maximumfilesize != 5000000):
        raise RuntimeError("Incompatible private PDF bucket")
    print("PDF bucket ready")


if __name__ == "__main__":
    from pathlib import Path
    import os
    from dotenv import dotenv_values
    if Path(".env.provision").exists():
        key = dotenv_values(".env.provision").get("APPWRITE_KEY")
        if not key:
            raise SystemExit("Missing APPWRITE_KEY in .env.provision")
        os.environ["APPWRITE_KEY"] = key
    try:
        setup(TablesDB(client()))
        bucket(Storage(client()))
    except AppwriteException as exc:
        raise SystemExit(f"Setup failed ({exc.code}). Check scopes and resources.") from None
