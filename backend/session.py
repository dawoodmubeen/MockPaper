from appwrite.exception import AppwriteException
from appwrite.services.account import Account
from fastapi import Request

from backend.config import client

COOKIE = "mockpaper"


def account(request):
    secret = request.cookies.get(COOKIE)
    if not secret or not secret.isascii() or not secret.isprintable():
        raise AppwriteException("Missing session", 401, "user_session_not_found")
    return Account(client(secret))


def current(request: Request):
    auth = account(request)
    if auth.get_session("current").provider != "google":
        raise AppwriteException("Google sign-in required", 401)
    return auth.get()
