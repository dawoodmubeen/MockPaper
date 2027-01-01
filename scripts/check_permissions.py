from getpass import getpass

from appwrite.exception import AppwriteException
from appwrite.services.account import Account
from appwrite.services.tables_db import TablesDB

from backend.config import DB, client, table


def verify():
    auth = Account(client())
    session = auth.create_email_password_session("student1@mockpaper.example.com", getpass("Demo password: "))
    scoped = client(session.secret)
    account = Account(scoped)
    db = TablesDB(scoped)
    try:
        own = account.get().id
        if own != "mockpaper-demo-1":
            raise SystemExit("Unexpected identity")
        ref = (DB, table("users"))
        db.get_row(*ref, own)
        try:
            db.get_row(*ref, "mockpaper-demo-2")
        except AppwriteException as exc:
            if exc.code not in (401, 403, 404):
                raise
        else:
            raise SystemExit("Cross-user read succeeded")
        try:
            db.update_row(*ref, own, {"demo": True})
        except AppwriteException as exc:
            if exc.code not in (401, 403):
                raise
        else:
            raise SystemExit("Direct write succeeded")
        print("Own read allowed, cross-user read and direct write denied.")
    finally:
        account.delete_session("current")


if __name__ == "__main__":
    try:
        verify()
    except AppwriteException as exc:
        raise SystemExit(f"Verification failed ({exc.code})") from None
