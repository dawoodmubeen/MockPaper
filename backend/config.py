import os
from urllib.parse import urlsplit

from appwrite.client import Client
from dotenv import load_dotenv

load_dotenv()
DB = os.getenv("APPWRITE_DATABASE", "mockpaper")
BUCKET = os.getenv("APPWRITE_PDF_BUCKET", "mockpaper-pdfs")
PDF_LIMIT = int(os.getenv("PDF_LIMIT_BYTES", "5000000"))
PAGE_LIMIT = int(os.getenv("PDF_PAGE_LIMIT", "30"))
if not 1 <= PDF_LIMIT <= 5000000 or not 1 <= PAGE_LIMIT <= 40:
    raise ValueError("Check PDF limits")
ORIGIN = os.getenv("ORIGIN", "")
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
