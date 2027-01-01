from appwrite.query import Query
from appwrite.services.storage import Storage
from appwrite.services.tables_db import TablesDB

from backend.config import client, DB, table
from backend.documents import cleanup
from backend.workspace import Workspace


def retry():
    db=TablesDB(client())
    storage=Storage(client())
    batch=db.list_rows(DB,table("file_cleanup"),queries=[Query.limit(50)])
    for row in batch.rows:
        if row.id!=row.data["file_id"]:
            raise RuntimeError("Invalid cleanup record")
        cleanup(Workspace(row.data["owner_id"],db),storage,row.id)
    print("Inspected",len(batch.rows),"cleanup records.")


if __name__=="__main__":
    retry()
