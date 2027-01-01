import os
from urllib.parse import urlsplit

from appwrite.client import Client
from dotenv import load_dotenv

load_dotenv()
DB = os.getenv("APPWRITE_DATABASE", "mockpaper")
BUCKET = os.getenv("APPWRITE_BUCKET", "mockpaper_pdfs")
ORIGIN = os.getenv("ORIGIN") or (f"https://{os.getenv('VERCEL_URL')}" if os.getenv("VERCEL_URL") else "")
SECURE = os.getenv("COOKIE_SECURE", "true") != "false"


def table(name):
    return os.getenv("TABLE_" + name.upper(), name)


def client(session=None):
    endpoint = os.getenv("APPWRITE_ENDPOINT", "")
    project = os.getenv("APPWRITE_PROJECT")
    key = os.getenv("APPWRITE_KEY")
    if not project or not key or not DB or not endpoint.startswith("https://") or not endpoint.endswith("/v1"):
        raise RuntimeError("Check Appwrite configuration")
    origin = urlsplit(ORIGIN)
    if not origin.hostname or ORIGIN != f"{origin.scheme}://{origin.netloc}" or (
        origin.scheme != "https" and (SECURE or origin.scheme != "http" or origin.hostname not in ("localhost", "127.0.0.1"))
    ):
        raise RuntimeError("Check ORIGIN and COOKIE_SECURE")
    result = Client().set_endpoint(endpoint).set_project(project)
    return result.set_session(session) if session else result.set_key(key)
