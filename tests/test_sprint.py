from types import SimpleNamespace as Object

import pytest
from appwrite.exception import AppwriteException
from fastapi.testclient import TestClient

from backend import main, store, session
from scripts import seed_demo, setup_appwrite

class Cloud:
    def __init__(self):
        self.accounts = {}
        self.rows = {}
        self.sessions = set()
        self.fail = False

    def get(self, uid):
        if uid not in self.accounts:
            raise AppwriteException("missing", 404)
        return self.accounts[uid]

    def create(self, uid, email, password=None, name=None):
        if any(u.email == email for u in self.accounts.values()):
            raise AppwriteException("duplicate", 409)
        self.accounts[uid] = Object(id=uid, email=email, name=name, labels=[], password=password)
        return self.accounts[uid]

    def get_row(self, db, table, uid):
        if uid not in self.rows:
            raise AppwriteException("missing", 404)
        return self.rows[uid]

    def create_row(self, db, table, uid, data, permissions):
        if self.fail:
            raise AppwriteException("secret", 500)
        self.rows[uid] = Object(data=data, permissions=permissions)
        return self.rows[uid]

    def update_row(self, db, table, uid, data):
        self.rows[uid].data.update(data)

    def list(self, **kwargs):
        return Object(users=list(self.accounts.values()))


class Session:
    def __init__(self, cloud, token):
        self.cloud = cloud
        self.token = token
        self.create = cloud.create

    def create_o_auth2_token(self, provider, success, failure, state):
        assert provider.value == "google"
        assert success == failure == main.ORIGIN + "/api/auth/callback"
        self.cloud.state = state
        return "https://accounts.google.com"

    def create_session(self, token, secret):
        assert secret == "test-secret"
        self.cloud.sessions.add(token)
        return Object(secret=token, provider="google", expire="2099-01-01T00:00:00Z")

    def get_session(self, session):
        self.get()
        return Object(provider=getattr(self.cloud, "provider", "google"))

    def get(self):
        if self.token not in self.cloud.sessions:
            raise AppwriteException("expired", 401)
        return self.cloud.get(self.token)

    def delete_session(self, session):
        if self.cloud.fail and self.cloud.rows:
            raise AppwriteException("secret", 500)
        self.get()
        self.cloud.sessions.remove(self.token)


@pytest.fixture
def env(monkeypatch):
    cloud = Cloud()
    main.attempts.clear()
    monkeypatch.setattr(main, "ORIGIN", "https://testserver")
    monkeypatch.setattr(main, "client", lambda session=None: session)
    monkeypatch.setattr(store, "client", lambda: cloud)
    monkeypatch.setattr(main, "Account", lambda token: Session(cloud, token))
    monkeypatch.setattr(session, "Account", lambda token: Session(cloud, token))
    monkeypatch.setattr(session, "client", lambda token: token)
    for module in (store, main):
        monkeypatch.setattr(module, "TablesDB", lambda client: cloud)
    monkeypatch.setattr(main, "Users", lambda client: cloud)
    with TestClient(main.app, base_url=main.ORIGIN, headers={"Origin":main.ORIGIN, "X-MockPaper":"1"}) as browser:
        yield browser, cloud


def sign_in(browser, cloud, uid="ada"):
    if uid not in cloud.accounts:
        cloud.create(uid, uid+"@example.com", None, "Ada")
    assert browser.post("/api/auth/google").status_code == 200
    return browser.get("/api/auth/callback", params=dict(state=cloud.state, tokenId=uid, secret="test-secret"), follow_redirects=False)


def test_session(env):
    browser, cloud = env
    assert browser.get("/api/profile").status_code == 401
    result = sign_in(browser, cloud)
    assert result.headers["location"] == "/#dashboard"
    assert "HttpOnly" in result.headers["set-cookie"]
    result = browser.get("/api/auth/me")
    assert browser.get("/api/auth/me").json() == result.json()
    assert browser.get("/api/admin/users").status_code == 403
    cloud.get(result.json()["id"]).labels.append("admin")
    assert browser.get("/api/admin/users").json()["users"][0]["role"] == "admin"
    cloud.fail = True
    assert browser.post("/api/auth/logout").status_code == 503
    cloud.fail = False
    token = browser.cookies.get(main.COOKIE)
    assert browser.post("/api/auth/logout").status_code == 200
    assert not browser.cookies
    browser.cookies.set(main.COOKIE, token)
    assert browser.get("/api/auth/me").status_code == 401
    assert browser.post("/api/auth/logout").status_code == 200


@pytest.mark.parametrize("state", ["", "forged", "replay"])
def test_state(env, state):
    browser, cloud = env
    assert browser.post("/api/auth/login").status_code == 404
    assert browser.post("/api/auth/register").status_code == 404
    browser.post("/api/auth/google")
    if state == "replay":
        state = cloud.state
        browser.cookies.clear()
    response = browser.get("/api/auth/callback", params=dict(state=state, tokenId="ada", secret="test-secret"), follow_redirects=False)
    assert response.headers["location"] == "/#login-failed"
    assert not cloud.sessions


def test_admin_pagination(env):
    browser, cloud = env
    sign_in(browser, cloud)
    cloud.get("ada").labels = ["admin"]
    for n in range(20):
        cloud.create(str(n), f"student{n}@example.com", name="Demo")
    page = browser.get("/api/admin/users").json()
    assert len(page["users"]) == 20
    assert page["next_cursor"] == page["users"][-1]["id"]
    assert set(page["users"][0]) == {"role", "email", "id"}


def test_non_google_session_denied(env):
    browser, cloud = env
    sign_in(browser, cloud)
    cloud.provider = "email"
    assert browser.get("/api/auth/me").status_code == 401
    assert browser.get("/api/profile").status_code == 401


def test_recovery_and_isolation(env):
    browser, cloud = env
    cloud.fail = True
    assert sign_in(browser, cloud).headers["location"] == "/#login-failed"
    assert not cloud.sessions
    cloud.fail = False
    sign_in(browser, cloud)
    user = browser.get("/api/auth/me").json()
    assert browser.get("/api/auth/me").status_code == 200 and len(cloud.rows) == 1
    assert cloud.rows[user["id"]].permissions == [f'read("user:{user["id"]}")']
    profile = dict(user["profile"], bio=" Hello ")
    for field in ("role", "email", "id", "demo"):
        assert browser.patch("/api/profile", json={**profile, field:"admin"}).status_code == 422
    assert browser.patch("/api/profile", json=profile).json()["bio"] == "Hello"
    sign_in(browser, cloud, "second")
    assert browser.get("/api/profile").json()["bio"] == ""
    assert cloud.rows[user["id"]].data["bio"] == "Hello"


def test_guard(env):
    browser = env[0]
    for header in ("Origin","X-MockPaper"):
        assert browser.post("/api/auth/google", headers={header:"bad"}).status_code == 403
    for _ in range(10):
        assert browser.post("/api/auth/google").status_code == 200
    assert browser.post("/api/auth/google").status_code == 429


def test_seed(env):
    cloud = env[1]
    for _ in range(2):
        seed_demo.seed(cloud)
    assert len(cloud.accounts) == len(cloud.rows) == 10


def test_setup():
    from appwrite.client import Client
    from appwrite.services.tables_db import TablesDB
    from unittest.mock import Mock

    transport = Mock(spec=Client)
    objects = {}
    def call(method, path, headers, data, **kwargs):
        if method.lower() == "get":
            if path not in objects:
                raise AppwriteException("missing", 404)
            return objects[path]
        data = dict(data)
        key = data.get("key", data.get("tableId", data.get("databaseId")))
        kind = path.split("/")[-1]
        if "/columns/" in path:
            path = path.rsplit("/",1)[0]
        item = {**data, "$id":key, "enabled":True, "status":"available", "array":False}
        if path == "/tablesdb":
            item["status"] = "ready"
        if "/columns" in path:
            item["type"] = {"float":"double"}.get(kind, kind)
            if kind == "datetime":
                item["format"] = "datetime"
        objects[path+"/"+key] = item
        return item

    transport.call.side_effect = call
    db = TablesDB(transport)
    setup_appwrite.setup(db)
    count = len(objects)
    setup_appwrite.setup(db)
    assert len(objects) == count
