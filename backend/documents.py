import asyncio
from typing import Literal

import fitz
from appwrite.exception import AppwriteException
from appwrite.id import ID
from appwrite.input_file import InputFile
from appwrite.query import Query
from appwrite.services.storage import Storage
from fastapi import APIRouter, Depends, File, Form, Query as Param, UploadFile
from fastapi.responses import Response
from pydantic import Field

from backend.config import BUCKET, DB, client, table
from backend.models import Input
from backend.workspace import Problem, Workspace, conflict, filters_for, missing, public, search, student, writes

documents_router = APIRouter()

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_PAGES = 100
CHUNK_SIZE = 7500


class DocumentUpdate(Input):
    title: str = Field(min_length=1, max_length=160)
    document_type: Literal["syllabus", "past_paper", "study_material"]


def extract_pdf(raw: bytes) -> tuple[int, list[tuple[int, int, str]]]:
    if not raw:
        raise Problem(422, "empty_file", "Uploaded file is empty.")
    if len(raw) > MAX_FILE_BYTES:
        raise Problem(413, "file_too_large", f"PDF exceeds maximum size of {MAX_FILE_BYTES // (1024 * 1024)} MB.")
    if not raw.lstrip().startswith(b"%PDF-"):
        raise Problem(422, "invalid_pdf", "File is not a valid PDF.")
    try:
        doc = fitz.open(stream=raw, filetype="pdf")
    except Exception:
        raise Problem(422, "corrupted_pdf", "PDF is corrupted or unreadable.")
    try:
        if doc.needs_pass or doc.is_encrypted:
            raise Problem(422, "encrypted_pdf", "Password-protected or encrypted PDFs are not supported.")
        page_count = len(doc)
        if page_count == 0:
            raise Problem(422, "empty_pdf", "PDF contains no pages.")
        if page_count > MAX_PAGES:
            raise Problem(422, "too_many_pages", f"PDF exceeds maximum of {MAX_PAGES} pages.")
        chunks: list[tuple[int, int, str]] = []
        has_text = False
        for idx in range(page_count):
            text = (doc[idx].get_text("text") or "").strip()
            if text:
                has_text = True
                for c_idx in range(0, len(text), CHUNK_SIZE):
                    chunks.append((idx + 1, (c_idx // CHUNK_SIZE) + 1, text[c_idx : c_idx + CHUNK_SIZE]))
        if not has_text:
            raise Problem(
                422,
                "textless_pdf",
                "This PDF does not contain readable text. Upload a text-based PDF. OCR is not included in this sprint.",
            )
        return page_count, chunks
    finally:
        doc.close()


def _document_referenced(ws: Workspace, doc_id: str) -> bool:
    exams = ws.rows("examinations", [Query.limit(100)]).rows
    for ex in exams:
        refs = (ex.data.get("source_document_ids") or "").split(",")
        if doc_id in [r.strip() for r in refs if r.strip()]:
            return True
    return False


def _save_pages(ws: Workspace, doc_id: str, chunks: list[tuple[int, int, str]]):
    created_ids = []
    try:
        for page_num, chunk_num, text in chunks:
            row = ws.create(
                "document_pages",
                {"document_id": doc_id, "page_number": page_num, "chunk_number": chunk_num, "text": text},
            )
            created_ids.append(row.id)
    except Exception:
        for cid in created_ids:
            try:
                ws.db.delete_row(DB, table("document_pages"), cid)
            except Exception:
                pass
        raise


def _delete_pages(ws: Workspace, doc_id: str):
    pages = ws.rows("document_pages", [Query.equal("document_id", doc_id), Query.limit(500)]).rows
    for p in pages:
        ws.db.delete_row(DB, table("document_pages"), p.id)


@documents_router.get("/documents")
def list_documents(
    q: str = "",
    subject_id: str | None = None,
    document_type: Literal["syllabus", "past_paper", "study_material"] | None = None,
    extraction_status: Literal["extracted", "failed"] | None = None,
    cursor: str | None = None,
    ws: Workspace = Depends(student),
):
    queries = [
        *filters_for(subject_id=subject_id, document_type=document_type, extraction_status=extraction_status),
        *search(q, "title"),
    ]
    return ws.page("documents", queries, cursor)


@documents_router.post("/documents", status_code=201)
async def upload_document(
    subject_id: str = Form(...),
    title: str = Form(..., min_length=1, max_length=160),
    document_type: Literal["syllabus", "past_paper", "study_material"] = Form(...),
    file: UploadFile = File(...),
    ws: Workspace = Depends(student),
):
    ws.get("subjects", subject_id)
    raw = await file.read()
    page_count, chunks = await asyncio.to_thread(extract_pdf, raw)
    storage = Storage(client())
    file_id = ID.unique()
    filename = (file.filename or "document.pdf")[:255]
    with writes:
        uploaded = storage.create_file(
            BUCKET,
            file_id,
            InputFile.from_bytes(raw, filename=filename, mime_type="application/pdf"),
            permissions=[],
        )
        try:
            doc_row = ws.create(
                "documents",
                {
                    "subject_id": subject_id,
                    "title": title.strip(),
                    "document_type": document_type,
                    "storage_file_id": uploaded.id,
                    "original_filename": filename,
                    "content_type": "application/pdf",
                    "file_size": len(raw),
                    "page_count": page_count,
                    "extraction_status": "extracted",
                    "extraction_error": None,
                },
            )
            _save_pages(ws, doc_row.id, chunks)
        except Exception:
            try:
                storage.delete_file(BUCKET, uploaded.id)
            except Exception:
                pass
            raise
    return public(doc_row)


@documents_router.get("/documents/{uid}")
def read_document(uid: str, ws: Workspace = Depends(student)):
    doc = ws.get("documents", uid)
    pages = ws.rows("document_pages", [Query.equal("document_id", uid), Query.order_asc("page_number"), Query.limit(200)]).rows
    data = public(doc)
    data["pages"] = [{"page_number": p.data["page_number"], "chunk_number": p.data["chunk_number"], "text": p.data["text"]} for p in pages]
    return data


@documents_router.patch("/documents/{uid}")
def update_document(uid: str, data: DocumentUpdate, ws: Workspace = Depends(student)):
    with writes:
        return public(ws.update("documents", uid, data.model_dump()))


@documents_router.get("/documents/{uid}/file")
def download_document(uid: str, ws: Workspace = Depends(student)):
    doc = ws.get("documents", uid)
    file_id = doc.data.get("storage_file_id")
    if not file_id:
        missing()
    raw = Storage(client()).get_file_download(BUCKET, file_id)
    filename = doc.data.get("original_filename") or "document.pdf"
    return Response(
        content=raw,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@documents_router.put("/documents/{uid}/file")
async def replace_document_file(uid: str, file: UploadFile = File(...), ws: Workspace = Depends(student)):
    doc = ws.get("documents", uid)
    if _document_referenced(ws, uid):
        conflict("Cannot replace a document referenced by an examination.")
    raw = await file.read()
    page_count, chunks = await asyncio.to_thread(extract_pdf, raw)
    storage = Storage(client())
    new_file_id = ID.unique()
    old_file_id = doc.data.get("storage_file_id")
    filename = (file.filename or "document.pdf")[:255]
    with writes:
        uploaded = storage.create_file(
            BUCKET,
            new_file_id,
            InputFile.from_bytes(raw, filename=filename, mime_type="application/pdf"),
            permissions=[],
        )
        try:
            updated = ws.update(
                "documents",
                uid,
                {
                    "storage_file_id": uploaded.id,
                    "original_filename": filename,
                    "content_type": "application/pdf",
                    "file_size": len(raw),
                    "page_count": page_count,
                    "extraction_status": "extracted",
                    "extraction_error": None,
                },
            )
            _delete_pages(ws, uid)
            _save_pages(ws, uid, chunks)
        except Exception:
            try:
                storage.delete_file(BUCKET, uploaded.id)
            except Exception:
                pass
            raise
        if old_file_id:
            try:
                storage.delete_file(BUCKET, old_file_id)
            except Exception:
                pass
    return public(updated)


@documents_router.delete("/documents/{uid}")
def delete_document(uid: str, ws: Workspace = Depends(student)):
    doc = ws.get("documents", uid)
    if _document_referenced(ws, uid):
        conflict("Cannot delete a document referenced by an examination.")
    file_id = doc.data.get("storage_file_id")
    with writes:
        _delete_pages(ws, uid)
        ws.db.delete_row(DB, table("documents"), uid)
        if file_id:
            try:
                Storage(client()).delete_file(BUCKET, file_id)
            except AppwriteException:
                pass
    return {"message": "Document deleted."}
