from contextlib import asynccontextmanager
from collections import deque
from pathlib import Path

from appwrite.query import Query
from appwrite.services.users import Users
from appwrite.services.tables_db import TablesDB
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.config import DB, table
from backend.models import Member, Page
from datetime import datetime
from threading import Lock
from time import monotonic

from appwrite.exception import AppwriteException
from secrets import compare_digest, token_urlsafe
from appwrite.enums.o_auth_provider import OAuthProvider
from fastapi.responses import RedirectResponse
from appwrite.services.account import Account
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.config import ORIGIN, SECURE, client
from backend.models import Identity, Profile
from backend.store import profile

@asynccontextmanager
async def lifespan(app):
    client()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
COOKIE = "mockpaper"
OPTIONS = dict(httponly=True, secure=SECURE, samesite="lax", path="/api")
attempts = {}
lock = Lock()


def error(status, code, message):
    return JSONResponse(dict(code=code, message=message), status)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method not in ("GET", "HEAD"):
        req_origin = (request.headers.get("origin") or "").rstrip("/")
        host_origin = f"{request.url.scheme}://{request.headers.get('host', '')}".rstrip("/")
        allowed_origins = {ORIGIN.rstrip("/"), host_origin, f"https://{request.headers.get('host', '')}".rstrip("/")}
        if req_origin not in allowed_origins or request.headers.get("x-mockpaper") != "1":
            return error(403, "origin", "Request origin rejected.")
        if request.url.path in ("/api/auth/google",):
            address = request.client.host
            now = monotonic()
            with lock:
                for key in list(attempts):
                    if attempts[key][-1] <= now - 60:
                        del attempts[key]
                times = attempts.setdefault(address, deque())
                while times and times[0] <= now - 60:
                    times.popleft()
                if len(times) >= 10:
                    return error(429, "limited", "Wait one minute before retrying.")
                times.append(now)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    # Avoid returning raw validation inputs or untrusted extra field names.
    fields = [str(item["loc"][-1]) for item in exc.errors() if item["type"] != "extra_forbidden"]
    return JSONResponse(dict(code="invalid", message="Check the highlighted fields.", fields=fields), 422)


@app.exception_handler(AppwriteException)
async def upstream(request, exc):
    if exc.code == 401 and exc.type != "general_unauthorized_scope":
        return error(401, "auth", "Check your credentials or sign in again.")
    if exc.type == "project_provider_disabled":
        return error(503, "provider", "Google sign-in is disabled in Appwrite. Contact the project administrator.")
    if exc.code == 403:
        return error(403, "forbidden", "Access denied.")
    if exc.code == 409:
        return error(409, "conflict", "Account already exists or data conflicts.")
    if exc.code == 429:
        return error(429, "limited", "Try again later.")
    return error(503, "unavailable", f"Appwrite error ({exc.code}, {exc.type}): {exc.message}")


@app.exception_handler(Exception)
async def unavailable(request, exc):
    if isinstance(exc, RuntimeError):
        return error(503, "unavailable", str(exc))
    return error(503, "unavailable", "Service unavailable. Please retry.")


@app.get("/api/health")
def health():
    return {"status":"ok"}


STATE_COOKIE = "mockpaper_oauth"
STATE_OPTIONS = {**OPTIONS, "path": "/api/auth/callback"}


@app.post("/api/auth/google")
def google(request: Request, response: Response):
    state = token_urlsafe(32)
    host_origin = f"{request.url.scheme}://{request.headers.get('host', '')}".rstrip("/")
    base = host_origin if host_origin.startswith("http") else ORIGIN.rstrip("/")
    callback = base + "/api/auth/callback"
    url = Account(client()).create_o_auth2_token(
        OAuthProvider.GOOGLE, success=callback, failure=callback, state=state
    )
    if not url or not url.startswith("https://"):
        return error(503, "provider", "Google sign-in is unavailable. Check the Appwrite provider settings.")
    response.set_cookie(STATE_COOKIE, state, max_age=600, **STATE_OPTIONS)
    return {"url": url}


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


def identity(user, row):
    return Identity(id=user.id, email=user.email, role="admin" if "admin" in user.labels else "student",
                    profile=Profile(**{key: row.data[key] for key in Profile.model_fields}))


@app.get("/api/auth/me")
def me(user=Depends(current)) -> Identity:
    return identity(user, profile(user))


@app.get("/api/auth/callback")
def callback(request: Request):
    response = RedirectResponse("/#login-failed", status_code=303, headers={"Referrer-Policy":"no-referrer"})
    response.delete_cookie(STATE_COOKIE, **STATE_OPTIONS)
    params = request.query_params
    state = params.get("state", "")
    expected = request.cookies.get(STATE_COOKIE, "")
    token = params.get("tokenId")
    secret = params.get("secret")
    if not state or not state.isascii() or not expected.isascii() or not compare_digest(state, expected):
        return response
    if not token or not secret or "error" in params:
        return response
    try:
        session = Account(client()).create_session(token, secret)
        if not session.secret:
            return response
        authenticated = Account(client(session.secret))
        try:
            if session.provider != "google":
                raise ValueError("Only Google sessions are accepted")
            profile(authenticated.get())
            response.set_cookie(COOKIE, session.secret, expires=datetime.fromisoformat(session.expire), **OPTIONS)
            response.headers["Location"] = "/#dashboard"
        except Exception:
            authenticated.delete_session("current")
    except Exception:
        return response
    return response


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    try:
        account(request).delete_session("current")
    except AppwriteException as exc:
        if exc.code not in (401, 404):
            raise
    response.delete_cookie(COOKIE, **OPTIONS)
    return {"message":"Signed out."}


@app.get("/api/profile")
def read_profile(user=Depends(current)) -> Profile:
    return me(user).profile


@app.patch("/api/profile")
def update_profile(data: Profile, user=Depends(current)) -> Profile:
    profile(user)
    TablesDB(client()).update_row(DB, table("users"), user.id, data.model_dump())
    return data


@app.get("/api/admin/users")
def members(cursor: str | None = None, user=Depends(current)) -> Page:
    if "admin" not in user.labels:
        return error(403, "forbidden", "Administrator access required.")
    queries = [Query.order_asc("$id"), Query.limit(21)]
    if cursor:
        queries.append(Query.cursor_after(cursor))
    batch = Users(client()).list(queries=queries, total=False).users
    users = [Member(id=u.id, email=u.email, role="admin" if "admin" in u.labels else "student") for u in batch[:20]]
    return Page(users=users, next_cursor=users[-1].id if len(batch) > 20 else None)


from backend.workspace import router, Problem

@app.exception_handler(Problem)
async def workspace_error(request, exc):
    return error(exc.status, exc.code, exc.message)


app.include_router(router)
assets = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/assets", StaticFiles(directory=assets), name="assets")


@app.get("/")
def home():
    return FileResponse(assets / "index.html")
