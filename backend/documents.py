from pathlib import PurePath
from threading import Lock
from typing import Literal
from urllib.parse import quote

import pymupdf
from appwrite.exception import AppwriteException
from appwrite.id import ID
from appwrite.input_file import InputFile
from appwrite.query import Query
from appwrite.services.storage import Storage
from fastapi import Depends, File, Form, UploadFile, Response
from pydantic import Field

from backend.config import BUCKET, DB, PAGE_LIMIT, PDF_LIMIT, client, table
from backend.models import Input
from backend.workspace import (Problem, conflict, filters_for, public, router, search, student, writes)

Kind = Literal["syllabus","past_paper","study_material"]
parse_lock = Lock()


class Metadata(Input):
    title: str = Field(min_length=1,max_length=160)
    document_type: Kind
    model_config = {"str_strip_whitespace":True,"extra":"forbid"}


def invalid(message):
    raise Problem(422,"pdf",message)


def extract(content):
    if len(content)>PDF_LIMIT:
        raise Problem(413,"size","PDF exceeds the configured upload limit.")
    if not content.startswith(b"%PDF-"):
        invalid("Upload a nonempty PDF.")
    try:
        with parse_lock, pymupdf.open(stream=content,filetype="pdf") as pdf:
            if pdf.is_repaired:
                invalid("The PDF is damaged.")
            if pdf.needs_pass or pdf.is_encrypted or pdf.metadata.get("encryption"):
                invalid("Remove password protection first.")
            if not 1 <= pdf.page_count <= PAGE_LIMIT:
                invalid(f"Upload a PDF with 1–{PAGE_LIMIT} pages.")
            pages = []
            for page in pdf:
                text=page.get_text().strip()
                if len(text.encode("utf-8"))>60000:
                    invalid("A page exceeds the 60 KB text limit.")
                pages.append(text)
    except Problem:
        raise
    except Exception:
        invalid("The PDF could not be read.")
    if not any(pages):
        invalid("This PDF does not contain readable text. Upload a text-based PDF. OCR is not included in this sprint.")
    return pages


def read_pdf(upload):
    name=PurePath((upload.filename or "").replace("\\","/")).name
    if not name.lower().endswith(".pdf") or len(name)>255 or upload.content_type!="application/pdf":
        invalid("Choose a PDF file with a valid filename.")
    content=upload.file.read(PDF_LIMIT+1)
    return name,content,extract(content)


def pages_for(ws, uid):
    return ws.rows("document_pages",[Query.equal("document_id",uid),Query.order_asc("page_number"),Query.limit(40)]).rows


def cleanup(ws, storage, file_id):
    if ws.exists("documents",storage_file_id=file_id):
        return
    try:
        storage.delete_file(BUCKET,file_id)
    except AppwriteException as exc:
        if exc.code!=404:
            raise
    ws.db.delete_row(DB,table("file_cleanup"),file_id)


def unreferenced(ws, doc):
    batch = ws.rows("examinations",[Query.equal("subject_id",doc.data["subject_id"]),Query.limit(101)])
    if len(batch.rows)>100:
        conflict("Too many related examinations to verify safely.")
    for exam in batch.rows:
        if doc.id in public(exam).get("source_ids",[]):
            conflict("This document is referenced by an examination. Remove the reference first.")
    if ws.exists("questions",source_id=doc.id):
        conflict("Remove the question source reference first.")


def save_pdf(ws, subject_id, metadata, pdf, previous=None, uid=None):
    name,content,pages=pdf
    storage=Storage(client())
    file_id=ID.unique()
    uid=uid or (previous.id if previous else ID.unique())
    data=dict(filename=name,content_type="application/pdf",file_size=len(content),page_count=len(pages),
              extraction_status="ready",storage_file_id=file_id,extraction_error=None)
    ws.create("file_cleanup",{"file_id":file_id},file_id)
    try:
        storage.create_file(BUCKET,file_id,InputFile.from_bytes(content,"document.pdf","application/pdf"),permissions=[])
        old_pages=pages_for(ws,uid) if previous else []
        with ws.transaction() as tx:
            if previous:
                old_id=previous.data["storage_file_id"]
                ws.create("file_cleanup",{"file_id":old_id},old_id,tx)
                ws.db.update_row(DB,table("documents"),uid,data,transaction_id=tx)
                for old in old_pages:
                    ws.db.delete_row(DB,table("document_pages"),old.id,transaction_id=tx)
            else:
                ws.create("documents",dict(data,subject_id=subject_id,**metadata),uid,tx)
            for number,text in enumerate(pages,1):
                ws.create("document_pages",dict(document_id=uid,page_number=number,text=text),tx=tx)
            ws.db.delete_row(DB,table("file_cleanup"),file_id,transaction_id=tx)
    except Exception:
        # The journal is removed atomically with the new metadata. A lost commit response
        # must never cause deletion of a referenced file.
        try:
            ws.get("file_cleanup",file_id)
            cleanup(ws,storage,file_id)
        except Exception:
            pass
        raise
    if previous:
        cleanup(ws,storage,old_id)
    return public(ws.get("documents",uid))


@router.post("/documents",status_code=201)
def upload(subject_id: str=Form(), title: str=Form(min_length=1,max_length=160), document_type: Kind=Form(),
           file: UploadFile=File(), ws=Depends(student)):
    if not title.strip():
        invalid("Enter a title.")
    ws.get("subjects",subject_id)
    pdf=read_pdf(file)
    with writes:
        if ws.get("subjects",subject_id).data["status"]!="active":
            conflict("Restore the subject before uploading.")
        return save_pdf(ws,subject_id,dict(title=title.strip(),document_type=document_type),pdf)


@router.get("/documents")
def documents(q: str="",subject_id: str|None=None,document_type: Kind|None=None,cursor: str|None=None,ws=Depends(student)):
    if subject_id:
        ws.get("subjects",subject_id)
    return ws.page("documents",search(q,"title")+filters_for(subject_id=subject_id,document_type=document_type),cursor)


@router.get("/documents/{uid}")
def document(uid: str,ws=Depends(student)):
    return public(ws.get("documents",uid))


@router.patch("/documents/{uid}")
def edit(uid: str,data: Metadata,ws=Depends(student)):
    with writes:
        return public(ws.update("documents",uid,data.model_dump()))


@router.get("/documents/{uid}/file")
def file_view(uid: str,download: bool=False,ws=Depends(student)):
    doc=ws.get("documents",uid).data
    data=Storage(client()).get_file_view(BUCKET,doc["storage_file_id"])
    mode="attachment" if download else "inline"
    return Response(data,media_type="application/pdf",headers={
        "Content-Disposition":mode+"; filename*=UTF-8''"+quote(doc["filename"]),
        "X-Content-Type-Options":"nosniff","Content-Security-Policy":"sandbox"})


@router.put("/documents/{uid}/file")
def replace(uid: str,file: UploadFile=File(),ws=Depends(student)):
    ws.get("documents",uid)
    pdf=read_pdf(file)
    with writes:
        doc=ws.get("documents",uid)
        unreferenced(ws,doc)
        return save_pdf(ws,doc.data["subject_id"],{},pdf,doc)


@router.delete("/documents/{uid}")
def delete(uid: str,ws=Depends(student)):
    with writes:
        doc=ws.get("documents",uid)
        unreferenced(ws,doc)
        file_id=doc.data["storage_file_id"]
        with ws.transaction() as tx:
            ws.create("file_cleanup",{"file_id":file_id},file_id,tx)
            for page in pages_for(ws,uid):
                ws.db.delete_row(DB,table("document_pages"),page.id,transaction_id=tx)
            ws.db.delete_row(DB,table("documents"),uid,transaction_id=tx)
        cleanup(ws,Storage(client()),file_id)
        return {"message":"Document deleted."}
