from appwrite.exception import AppwriteException
from appwrite.permission import Permission
from appwrite.role import Role
from appwrite.services.tables_db import TablesDB

from backend.config import DB, client, table
from backend.models import Profile

def profile(user, demo=False):
    db = TablesDB(client())
    ref = (DB, table("users"), user.id)
    try:
        return checked(db.get_row(*ref), user.id)
    except AppwriteException as exc:
        if exc.code != 404:
            raise
    data = Profile(display_name=user.name or "Student", institution="", study_level="", bio="")
    try:
        return db.create_row(*ref, {**data.model_dump(), "demo":demo}, [Permission.read(Role.user(user.id))])
    except AppwriteException as exc:
        if exc.code != 409:
            raise
        return checked(db.get_row(*ref), user.id)


def checked(row, uid):
    if row.permissions != [Permission.read(Role.user(uid))]:
        raise RuntimeError("Unexpected profile permissions")
    return row
