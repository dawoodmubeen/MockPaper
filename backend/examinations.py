from typing import Literal

from appwrite.query import Query
from fastapi import APIRouter, Depends
from pydantic import Field

from backend.config import DB, table
from backend.models import Input
from backend.workspace import Problem, Workspace, conflict, filters_for, missing, public, search, student, writes

examinations_router = APIRouter()


class ExamInput(Input):
    subject_id: str = Field(min_length=1, max_length=36)
    title: str = Field(min_length=1, max_length=160)
    instructions: str = Field(default="", max_length=2000)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    duration: int = Field(ge=5, le=300)
    total_marks: int = Field(ge=1, le=500)
    mcq_count: int = Field(ge=0, le=100)
    short_count: int = Field(ge=0, le=50)
    long_count: int = Field(ge=0, le=20)
    source_document_ids: list[str] = Field(default_factory=list, max_length=20)
    status: Literal["draft", "archived"] = "draft"


class OptionInput(Input):
    text: str = Field(min_length=1, max_length=2000)
    correct: bool = False


class QuestionInput(Input):
    type: Literal["mcq", "short", "long"]
    topic: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=8000)
    marks: int = Field(ge=1, le=100)
    options: list[OptionInput] = Field(default_factory=list, max_length=6)
    expected_answer: str = Field(default="", max_length=4000)
    rubric: str = Field(default="", max_length=4000)
    source_document_id: str | None = Field(default=None, max_length=36)
    source_page: int | None = Field(default=None, ge=1, le=1000)


class QuestionOrderInput(Input):
    question_ids: list[str] = Field(min_length=1, max_length=200)


def _validate_exam_config(ws: Workspace, data: ExamInput):
    ws.get("subjects", data.subject_id)
    if data.mcq_count + data.short_count + data.long_count < 1:
        raise Problem(422, "invalid", "At least one question must be requested.")
    for doc_id in data.source_document_ids:
        doc = ws.get("documents", doc_id)
        if doc.data.get("subject_id") != data.subject_id:
            raise Problem(422, "invalid", "Source documents must belong to the selected subject.")


def _validate_question_input(ws: Workspace, exam, data: QuestionInput):
    if data.source_document_id:
        doc = ws.get("documents", data.source_document_id)
        if doc.data.get("subject_id") != exam.data.get("subject_id"):
            raise Problem(422, "invalid", "Source document must belong to the examination subject.")
    if data.type == "mcq":
        if len(data.options) < 2 or len(data.options) > 6:
            raise Problem(422, "invalid", "MCQs require between 2 and 6 options.")
        normalized = [o.text.strip().lower() for o in data.options]
        if any(not t for t in normalized):
            raise Problem(422, "invalid", "MCQ options cannot be blank.")
        if len(set(normalized)) != len(normalized):
            raise Problem(422, "invalid", "MCQ options must be unique.")
        if sum(1 for o in data.options if o.correct) != 1:
            raise Problem(422, "invalid", "MCQs must have exactly one correct option.")
    else:
        if not data.expected_answer.strip():
            raise Problem(422, "invalid", "Short and long questions require an expected answer.")
        if not data.rubric.strip():
            raise Problem(422, "invalid", "Short and long questions require a marking rubric.")


def _load_questions(ws: Workspace, exam_id: str) -> list[dict]:
    q_rows = ws.rows("questions", [Query.equal("examination_id", exam_id), Query.order_asc("position"), Query.limit(200)]).rows
    result = []
    for q in q_rows:
        item = public(q)
        opts = ws.rows("options", [Query.equal("question_id", q.id), Query.order_asc("position"), Query.limit(10)]).rows
        marking_rows = ws.rows("question_marking", [Query.equal("question_id", q.id), Query.limit(1)]).rows
        marking = public(marking_rows[0]) if marking_rows else {}
        item["options"] = [public(o) for o in opts]
        item["marking"] = marking
        result.append(item)
    return result


def _reset_draft_if_ready(ws: Workspace, exam):
    if exam.data.get("status") == "ready":
        ws.update("examinations", exam.id, {"status": "draft"})


def _delete_question_children(ws: Workspace, qid: str):
    for o in ws.rows("options", [Query.equal("question_id", qid), Query.limit(20)]).rows:
        ws.db.delete_row(DB, table("options"), o.id)
    for m in ws.rows("question_marking", [Query.equal("question_id", qid), Query.limit(5)]).rows:
        ws.db.delete_row(DB, table("question_marking"), m.id)


def _check_readiness(ws: Workspace, exam) -> list[str]:
    errors = []
    questions = _load_questions(ws, exam.id)
    counts = {"mcq": 0, "short": 0, "long": 0}
    total_marks = 0
    for idx, q in enumerate(questions, 1):
        qtype = q["type"]
        counts[qtype] = counts.get(qtype, 0) + 1
        total_marks += q["marks"]
        if q.get("position") != idx:
            errors.append(f"Question {idx} has invalid ordering.")
        marking = q.get("marking") or {}
        if qtype == "mcq":
            opts = q.get("options", [])
            if len(opts) < 2:
                errors.append(f"MCQ '{q['topic']}' needs at least 2 options.")
            correct_id = marking.get("correct_option_id")
            if not correct_id or correct_id not in [o["id"] for o in opts]:
                errors.append(f"MCQ '{q['topic']}' is missing a valid correct option.")
        else:
            if not (marking.get("expected_answer") or "").strip():
                errors.append(f"Question '{q['topic']}' is missing an expected answer.")
            if not (marking.get("rubric") or "").strip():
                errors.append(f"Question '{q['topic']}' is missing a marking rubric.")

    for kind, label in (("mcq", "MCQ"), ("short", "Short"), ("long", "Long")):
        expected = exam.data.get(f"{kind}_count", 0)
        if counts[kind] != expected:
            errors.append(f"Expected {expected} {label} questions, found {counts[kind]}.")
    if total_marks != exam.data.get("total_marks", 0):
        errors.append(f"Total question marks ({total_marks}) must equal configured total marks ({exam.data.get('total_marks')}).")
    return errors


@examinations_router.get("/examinations")
def list_examinations(
    q: str = "",
    subject_id: str | None = None,
    difficulty: Literal["easy", "medium", "hard"] | None = None,
    status: Literal["draft", "ready", "archived"] | None = None,
    cursor: str | None = None,
    ws: Workspace = Depends(student),
):
    queries = [*filters_for(subject_id=subject_id, difficulty=difficulty, status=status), *search(q, "title")]
    return ws.page("examinations", queries, cursor)


@examinations_router.post("/examinations", status_code=201)
def create_examination(data: ExamInput, ws: Workspace = Depends(student)):
    _validate_exam_config(ws, data)
    payload = data.model_dump()
    payload["source_document_ids"] = ",".join(data.source_document_ids)
    payload["creation_source"] = "manual"
    with writes:
        return public(ws.create("examinations", payload))


@examinations_router.get("/examinations/{uid}")
def read_examination(uid: str, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    data = public(exam)
    data["source_document_ids"] = [s for s in (data.get("source_document_ids") or "").split(",") if s]
    data["questions"] = _load_questions(ws, uid)
    return data


@examinations_router.patch("/examinations/{uid}")
def update_examination(uid: str, data: ExamInput, ws: Workspace = Depends(student)):
    _validate_exam_config(ws, data)
    payload = data.model_dump()
    payload["source_document_ids"] = ",".join(data.source_document_ids)
    with writes:
        return public(ws.update("examinations", uid, payload))


@examinations_router.delete("/examinations/{uid}")
def delete_examination(uid: str, ws: Workspace = Depends(student)):
    ws.get("examinations", uid)
    if ws.db.list_rows(DB, table("attempts"), queries=[Query.equal("examination_id", uid), Query.limit(1)]).rows:
        conflict("Cannot delete an examination that has student attempts. Archive it instead.")
    with writes:
        for q in ws.rows("questions", [Query.equal("examination_id", uid), Query.limit(200)]).rows:
            _delete_question_children(ws, q.id)
            ws.db.delete_row(DB, table("questions"), q.id)
        ws.db.delete_row(DB, table("examinations"), uid)
    return {"message": "Examination deleted."}


@examinations_router.get("/examinations/{uid}/questions")
def list_questions(uid: str, ws: Workspace = Depends(student)):
    ws.get("examinations", uid)
    return {"items": _load_questions(ws, uid)}


@examinations_router.post("/examinations/{uid}/questions", status_code=201)
def add_question(uid: str, data: QuestionInput, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    _validate_question_input(ws, exam, data)
    existing = ws.rows("questions", [Query.equal("examination_id", uid), Query.limit(200)]).rows
    position = len(existing) + 1
    with writes:
        _reset_draft_if_ready(ws, exam)
        q_row = ws.create(
            "questions",
            {
                "examination_id": uid,
                "type": data.type,
                "topic": data.topic.strip(),
                "text": data.text.strip(),
                "marks": data.marks,
                "position": position,
                "source_document_id": data.source_document_id,
                "source_page": data.source_page,
            },
        )
        correct_option_id = None
        if data.type == "mcq":
            for idx, opt in enumerate(data.options, 1):
                o_row = ws.create("options", {"question_id": q_row.id, "text": opt.text.strip(), "position": idx})
                if opt.correct:
                    correct_option_id = o_row.id
        ws.create(
            "question_marking",
            {
                "question_id": q_row.id,
                "correct_option_id": correct_option_id,
                "expected_answer": data.expected_answer.strip() or None,
                "rubric": data.rubric.strip() or None,
            },
        )
    return public(q_row)


@examinations_router.patch("/examinations/{uid}/questions/{qid}")
def update_question(uid: str, qid: str, data: QuestionInput, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    q_row = ws.get("questions", qid)
    if q_row.data.get("examination_id") != uid:
        missing()
    _validate_question_input(ws, exam, data)
    with writes:
        _reset_draft_if_ready(ws, exam)
        updated = ws.update(
            "questions",
            qid,
            {
                "type": data.type,
                "topic": data.topic.strip(),
                "text": data.text.strip(),
                "marks": data.marks,
                "source_document_id": data.source_document_id,
                "source_page": data.source_page,
            },
        )
        _delete_question_children(ws, qid)
        correct_option_id = None
        if data.type == "mcq":
            for idx, opt in enumerate(data.options, 1):
                o_row = ws.create("options", {"question_id": qid, "text": opt.text.strip(), "position": idx})
                if opt.correct:
                    correct_option_id = o_row.id
        ws.create(
            "question_marking",
            {
                "question_id": qid,
                "correct_option_id": correct_option_id,
                "expected_answer": data.expected_answer.strip() or None,
                "rubric": data.rubric.strip() or None,
            },
        )
    return public(updated)


@examinations_router.delete("/examinations/{uid}/questions/{qid}")
def delete_question(uid: str, qid: str, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    q_row = ws.get("questions", qid)
    if q_row.data.get("examination_id") != uid:
        missing()
    with writes:
        _reset_draft_if_ready(ws, exam)
        _delete_question_children(ws, qid)
        ws.db.delete_row(DB, table("questions"), qid)
        remaining = ws.rows("questions", [Query.equal("examination_id", uid), Query.order_asc("position"), Query.limit(200)]).rows
        for idx, row in enumerate(remaining, 1):
            if row.data.get("position") != idx:
                ws.update("questions", row.id, {"position": idx})
    return {"message": "Question deleted."}


@examinations_router.put("/examinations/{uid}/question-order")
def reorder_questions(uid: str, data: QuestionOrderInput, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    existing = ws.rows("questions", [Query.equal("examination_id", uid), Query.limit(200)]).rows
    existing_ids = {r.id for r in existing}
    if set(data.question_ids) != existing_ids or len(data.question_ids) != len(existing_ids):
        raise Problem(422, "invalid", "Question order list must include every question in the examination.")
    with writes:
        _reset_draft_if_ready(ws, exam)
        for idx, qid in enumerate(data.question_ids, 1):
            ws.update("questions", qid, {"position": idx})
    return {"message": "Question order updated."}


@examinations_router.post("/examinations/{uid}/validate")
def validate_examination(uid: str, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    errors = _check_readiness(ws, exam)
    return {"valid": len(errors) == 0, "errors": errors}


@examinations_router.post("/examinations/{uid}/ready")
def mark_examination_ready(uid: str, ws: Workspace = Depends(student)):
    exam = ws.get("examinations", uid)
    errors = _check_readiness(ws, exam)
    if errors:
        raise Problem(422, "not_ready", " ".join(errors))
    with writes:
        return public(ws.update("examinations", uid, {"status": "ready"}))
