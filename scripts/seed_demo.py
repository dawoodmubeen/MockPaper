import os

import fitz
from appwrite.exception import AppwriteException
from appwrite.input_file import InputFile
from appwrite.services.storage import Storage
from appwrite.services.tables_db import TablesDB
from appwrite.services.users import Users

from backend.config import BUCKET, DB, client, table
from backend.store import profile

NAMES = [
    "Ayesha Malik", "Zain Ahmed", "Hira Khan", "Ali Raza", "Mina Noor",
    "Omar Shah", "Sara Hussain", "Bilal Akram", "Nadia Mir", "Amir Javed",
]

SUBJECTS = [
    ("Operating Systems", "CS301"),
    ("Database Systems", "CS302"),
    ("Computer Networks", "CS303"),
    ("Software Engineering", "CS304"),
    ("Artificial Intelligence", "CS305"),
    ("Data Structures", "CS201"),
    ("Discrete Mathematics", "MT201"),
    ("Linear Algebra", "MT202"),
    ("Compiler Construction", "CS401"),
    ("Information Security", "CS402"),
]


def _make_pdf_bytes(title: str, body: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), f"{title}\n\n{body}")
    data = doc.tobytes()
    doc.close()
    return data


def seed(users_svc, db, storage):
    uids = []
    for number, name in enumerate(NAMES, 1):
        uid = f"mockpaper-demo-{number}"
        email = f"student{number}@mockpaper.example.com"
        try:
            user = users_svc.get(uid)
        except AppwriteException as exc:
            if exc.code != 404:
                raise
            user = users_svc.create(uid, email=email, name=name)
        profile(user, demo=True)
        uids.append(uid)

    for idx, (sub_name, code) in enumerate(SUBJECTS, 1):
        owner = uids[(idx - 1) % 2]
        sub_id = f"demo-sub-{idx}"
        try:
            db.get_row(DB, table("subjects"), sub_id)
        except AppwriteException:
            db.create_row(DB, table("subjects"), sub_id, {
                "owner_id": owner, "name": sub_name, "code": code,
                "description": f"Core coursework for {sub_name}", "status": "active",
            }, permissions=[])

        doc_id = f"demo-doc-{idx}"
        try:
            db.get_row(DB, table("documents"), doc_id)
        except AppwriteException:
            pdf_bytes = _make_pdf_bytes(sub_name, f"Lecture notes and syllabus for {sub_name} ({code}).")
            file_id = f"demo-file-{idx}"
            try:
                storage.create_file(BUCKET, file_id, InputFile.from_bytes(pdf_bytes, filename=f"{code}.pdf", mime_type="application/pdf"), permissions=[])
            except AppwriteException:
                pass
            db.create_row(DB, table("documents"), doc_id, {
                "owner_id": owner, "subject_id": sub_id, "title": f"{sub_name} Syllabus",
                "document_type": "syllabus", "storage_file_id": file_id,
                "original_filename": f"{code}.pdf", "content_type": "application/pdf",
                "file_size": len(pdf_bytes), "page_count": 1, "extraction_status": "extracted",
            }, permissions=[])
            db.create_row(DB, table("document_pages"), f"demo-page-{idx}", {
                "owner_id": owner, "document_id": doc_id, "page_number": 1, "chunk_number": 1,
                "text": f"Lecture notes and syllabus for {sub_name} ({code}).",
            }, permissions=[])

        exam_id = f"demo-exam-{idx}"
        try:
            db.get_row(DB, table("examinations"), exam_id)
        except AppwriteException:
            db.create_row(DB, table("examinations"), exam_id, {
                "owner_id": owner, "subject_id": sub_id, "title": f"{sub_name} Midterm",
                "instructions": "Answer all questions.", "difficulty": "medium",
                "duration": 60, "total_marks": 20, "mcq_count": 1, "short_count": 1, "long_count": 1,
                "status": "ready", "creation_source": "manual", "source_document_ids": doc_id,
            }, permissions=[])
            # 3 questions per exam = 30 questions total
            q1 = f"demo-q-{idx}-1"
            db.create_row(DB, table("questions"), q1, {
                "owner_id": owner, "examination_id": exam_id, "type": "mcq",
                "topic": sub_name, "text": f"Which concept is central to {sub_name}?",
                "marks": 5, "position": 1, "source_document_id": doc_id, "source_page": 1,
            }, permissions=[])
            opt1 = f"demo-opt-{idx}-1"
            db.create_row(DB, table("options"), opt1, {"owner_id": owner, "question_id": q1, "text": "Core principle", "position": 1}, permissions=[])
            db.create_row(DB, table("options"), f"demo-opt-{idx}-2", {"owner_id": owner, "question_id": q1, "text": "Unrelated topic", "position": 2}, permissions=[])
            db.create_row(DB, table("question_marking"), f"demo-qm-{idx}-1", {"owner_id": owner, "question_id": q1, "correct_option_id": opt1}, permissions=[])

            q2 = f"demo-q-{idx}-2"
            db.create_row(DB, table("questions"), q2, {
                "owner_id": owner, "examination_id": exam_id, "type": "short",
                "topic": sub_name, "text": f"Briefly explain a key mechanism in {sub_name}.",
                "marks": 5, "position": 2,
            }, permissions=[])
            db.create_row(DB, table("question_marking"), f"demo-qm-{idx}-2", {
                "owner_id": owner, "question_id": q2, "expected_answer": "Clear definition and example.", "rubric": "3 marks definition, 2 marks example.",
            }, permissions=[])

            q3 = f"demo-q-{idx}-3"
            db.create_row(DB, table("questions"), q3, {
                "owner_id": owner, "examination_id": exam_id, "type": "long",
                "topic": sub_name, "text": f"Design and analyze a solution using {sub_name} principles.",
                "marks": 10, "position": 3,
            }, permissions=[])
            db.create_row(DB, table("question_marking"), f"demo-qm-{idx}-3", {
                "owner_id": owner, "question_id": q3, "expected_answer": "Complete architecture and trade-offs.", "rubric": "5 marks design, 5 marks analysis.",
            }, permissions=[])

    print("10 demo users, 10 subjects, 10 documents, 10 examinations, and 30 questions ready.")


if __name__ == "__main__":
    if os.getenv("DEMO_ENABLED") != "true":
        raise SystemExit("Set DEMO_ENABLED=true in a test project first.")
    try:
        c = client()
        seed(Users(c), TablesDB(c), Storage(c))
    except AppwriteException as exc:
        raise SystemExit(f"Seed failed ({exc.code})") from None
