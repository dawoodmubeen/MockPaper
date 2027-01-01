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
        return db.get_row(*ref)
    except AppwriteException as exc:
        if exc.code != 404:
            raise
    data = Profile(display_name=user.name or "Student", institution="", study_level="", bio="")
    try:
        return db.create_row(*ref, {**data.model_dump(), "demo":demo}, [Permission.read(Role.user(user.id))])
    except AppwriteException as exc:
        if exc.code != 409:
            raise
        return db.get_row(*ref)
