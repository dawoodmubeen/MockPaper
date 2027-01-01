import os
from getpass import getpass

from appwrite.exception import AppwriteException
from appwrite.services.users import Users

from backend.config import client
from backend.store import profile

NAMES = ["Ayesha Malik", "Zain Ahmed", "Hira Khan", "Ali Raza", "Mina Noor",
         "Omar Shah", "Sara Hussain", "Bilal Akram", "Nadia Mir", "Amir Javed"]


def seed(users, password):
    if not 12 <= len(password) <= 256:
        raise SystemExit("Use 12–256 characters.")
    for number, name in enumerate(NAMES, 1):
        uid = f"mockpaper-demo-{number}"
        email = f"student{number}@mockpaper.example.com"
        try:
            user = users.get(uid)
        except AppwriteException as exc:
            if exc.code != 404:
                raise
            user = users.create(uid, email=email, password=password, name=name)
        if user.email != email or user.name != name or user.labels:
            raise SystemExit("Demo account conflict: " + uid)
        if not profile(user, demo=True).data["demo"]:
            raise SystemExit("Demo profile conflict: " + uid)
    print("10 demo accounts and profiles ready.")


if __name__ == "__main__":
    if os.getenv("DEMO_ENABLED") != "true":
        raise SystemExit("Set DEMO_ENABLED=true in a test project first.")
    try:
        seed(Users(client()), getpass("Demo password: "))
    except AppwriteException as exc:
        raise SystemExit(f"Seed failed ({exc.code})") from None
