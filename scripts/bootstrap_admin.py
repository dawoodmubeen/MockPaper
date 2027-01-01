import argparse

from appwrite.exception import AppwriteException
from appwrite.services.users import Users

from backend.config import client


def promote(users, user_id):
    user = users.get(user_id)
    if not user.status or not user.email:
        raise SystemExit("Choose an active email account.")
    if "admin" not in user.labels:
        users.update_labels(user.id, [*user.labels, "admin"])
    print("Admin label confirmed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("user_id")
    try:
        promote(Users(client()), parser.parse_args().user_id)
    except AppwriteException as exc:
        raise SystemExit(f"Admin setup failed ({exc.code})") from None
