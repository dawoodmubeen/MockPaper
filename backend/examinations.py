import json
from typing import Literal

from appwrite.id import ID
from appwrite.query import Query
from fastapi import Depends, Query as Param
from pydantic import Field, model_validator

from backend.config import DB, table
from backend.models import Input
from backend.workspace import (Problem, conflict, filters_for, missing, public, router, search, student, writes)

Difficulty = Literal["easy","medium","hard"]
Status = Literal["draft","ready","archived"]
MAX_QUESTIONS = 15
BASE = "/examinations"


class Blueprint(Input):
    subject_id: str = Field(min_length=1,max_length=36)
    title: str = Field(min_length=1,max_length=160)
    instructions: str = Field("",max_length=2000)
    difficulty: Difficulty
    duration: int = Field(ge=1,le=300,strict=True)
    total_marks: int = Field(ge=1,le=1000,strict=True)
    mcq_count: int = Field(ge=0,le=15,strict=True)
    short_count: int = Field(ge=0,le=15,strict=True)
    long_count: int = Field(ge=0,le=15,strict=True)
    source_ids: list[str] = Field(default_factory=list,max_length=10)
    model_config = {"extra":"forbid","str_strip_whitespace":True}

    @model_validator(mode="after")
    def counts(self):
        if not 1<=self.mcq_count+self.short_count+self.long_count<=MAX_QUESTIONS:
            raise ValueError("Choose 1–15 questions.")
        if len(set(self.source_ids))!=len(self.source_ids):
            raise ValueError("Choose each source once.")
        return self


class Question(Input):
    type: Literal["mcq","short","long"]
    text: str = Field(min_length=1,max_length=8000)
    topic: str = Field(min_length=1,max_length=160)
    marks: int = Field(ge=1,le=1000,strict=True)
    options: list[str] = Field(default_factory=list,max_length=4)
    correct: int|None = Field(None,strict=True)
    expected_answer: str = Field("",max_length=4000)
    rubric: str = Field("",max_length=2000)
    source_id: str|None = Field(None,max_length=36)
    page: int|None = Field(None,ge=1,strict=True)
    model_config = {"extra":"forbid","str_strip_whitespace":True}

    @model_validator(mode="after")
    def marking(self):
        if self.type=="mcq":
            normalized = [" ".join(o.split()).casefold() for o in self.options]
            if not 2<=len(normalized)<=4 or any(not o or len(o)>2000 for o in normalized) or len(set(normalized))!=len(normalized):
                raise ValueError("Provide 2–4 distinct, nonempty options.")
            if self.correct is None or not 0<=self.correct<len(self.options) or self.expected_answer or self.rubric:
                raise ValueError("Select exactly one correct option.")
        elif self.options or self.correct is not None or not self.expected_answer or not self.rubric:
            raise ValueError("Provide an expected answer and marking rubric.")
        if self.page and not self.source_id:
            raise ValueError("Select a source document for the page.")
        return self


class Order(Input):
    ids: list[str] = Field(max_length=MAX_QUESTIONS)


class Change(Input):
    status: Literal["archived","draft"]


def check_source(ws,subject_id,uid,page=None):
    doc=ws.get("documents",uid).data
    if doc["subject_id"]!=subject_id or doc["extraction_status"]!="ready":
        conflict("Select a readable document from the examination subject.")
    if page and page>doc["page_count"]:
        conflict("Page exceeds the source document length.")


def blueprint(ws,data):
    if ws.get("subjects",data.subject_id).data["status"]!="active":
        conflict("Restore this subject first.")
    for uid in data.source_ids:
        check_source(ws,data.subject_id,uid)
    return {**data.model_dump(),"source_ids":json.dumps(data.source_ids),"source":"manual","status":"draft"}


def editable(ws,uid,allow_archive=False):
    exam=ws.get("examinations",uid)
    if exam.data["status"]=="archived" and not allow_archive:
        conflict("Restore the examination before editing.")
    attempts=ws.db.list_rows(DB,table("attempts"),queries=[Query.equal("examination_id",uid),Query.limit(1)],total=False)
    if attempts.rows:
        conflict("This paper has attempts. Archive it to retain its history.")
    return exam


def questions(ws,uid):
    return ws.rows("questions",[Query.equal("examination_id",uid),Query.order_asc("position"),Query.limit(MAX_QUESTIONS+1)]).rows


def options(ws,uid):
    return ws.rows("options",[Query.equal("question_id",uid),Query.order_asc("position"),Query.limit(5)]).rows


def author(row,mark,opts):
    if mark["question_id"]!=row.id or any(o.data["position"]!=i for i,o in enumerate(opts)):
        conflict("Invalid marking or option ordering.")
    answer=next((i for i,o in enumerate(opts) if o.id==mark.get("correct_option_id")),None)
    return {**public(row),"options":[o.data["text"] for o in opts],"correct":answer,
            "expected_answer":mark.get("expected_answer") or "","rubric":mark.get("rubric") or ""}


def author_rows(ws, rows):
    if not rows:
        return []
    ids=[row.id for row in rows]
    related=[Query.equal("question_id",ids)]
    marks=ws.rows("question_marking",[*related,Query.limit(MAX_QUESTIONS+1)]).rows
    by_id={mark.id:mark.data for mark in marks}
    choices=ws.rows("options",[*related,Query.order_asc("position"),Query.limit(MAX_QUESTIONS*4+1)]).rows
    grouped={uid:[] for uid in ids}
    for option in choices:
        grouped[option.data["question_id"]].append(option)
    if set(by_id)!=set(ids):
        conflict("A question is missing its marking record.")
    return [author(row,by_id[row.id],grouped[row.id]) for row in rows]


def validate(ws,exam):
    data=public(exam)
    errors=[]
    rows=questions(ws,exam.id)
    for kind in ("mcq","short","long"):
        count=sum(row.data["type"]==kind for row in rows)
        target=data[kind+"_count"]
        if count!=target:
            errors.append(f"{kind.upper()} questions: expected {target}, found {count}.")
    marks=sum(row.data["marks"] for row in rows)
    if marks!=data["total_marks"]:
        errors.append(f"Marks: expected {data['total_marks']}, found {marks}.")
    for source in data["source_ids"]:
        check_source(ws,data["subject_id"],source)
    authored=author_rows(ws,rows)
    for i,row in enumerate(rows,1):
        if row.data["position"]!=i:
            errors.append(f"Question {i} has an invalid position.")
        try:
            question=Question.model_validate({key:value for key,value in authored[i-1].items() if key in Question.model_fields})
            if question.source_id:
                check_source(ws,data["subject_id"],question.source_id,question.page)
        except (ValueError,Problem):
            errors.append(f"Question {i} has invalid content, marking or sources.")
    return errors


@router.get(BASE)
def listing(q: str=Param("",max_length=100),subject_id: str|None=None,difficulty: Difficulty|None=None,
            status: Status|Literal["active","all"]="active",cursor: str|None=None,ws=Depends(student)):
    if subject_id:
        ws.get("subjects",subject_id)
    queries=search(q,"title")+filters_for(subject_id=subject_id,difficulty=difficulty)
    if status!="all":
        queries.append(Query.equal("status",["draft","ready"] if status=="active" else status))
    return ws.page("examinations",queries,cursor)


@router.post(BASE,status_code=201)
def create(data: Blueprint,ws=Depends(student)):
    with writes:
        return public(ws.create("examinations",blueprint(ws,data)))


@router.get(BASE+"/{uid}")
def detail(uid: str,ws=Depends(student)):
    return public(ws.get("examinations",uid))


@router.patch(BASE+"/{uid}")
def edit(uid: str,data: Blueprint,ws=Depends(student)):
    with writes:
        exam=editable(ws,uid)
        if data.subject_id!=exam.data["subject_id"] and questions(ws,uid):
            conflict("Remove questions before changing subjects.")
        return public(ws.update("examinations",uid,blueprint(ws,data)))


@router.post(BASE+"/{uid}/status")
def status(uid: str,data: Change,ws=Depends(student)):
    with writes:
        if data.status=="draft":
            editable(ws,uid,True)
        return public(ws.update("examinations",uid,data.model_dump()))


@router.post(BASE+"/{uid}/validate")
def check(uid: str,ws=Depends(student)):
    return {"errors":validate(ws,ws.get("examinations",uid))}


@router.post(BASE+"/{uid}/ready")
def ready(uid: str,ws=Depends(student)):
    with writes:
        errors=validate(ws,editable(ws,uid))
        if errors:
            conflict(" ".join(errors))
        return public(ws.update("examinations",uid,{"status":"ready"}))


@router.get(BASE+"/{uid}/questions")
def authoring(uid: str,ws=Depends(student)):
    ws.get("examinations",uid)
    return author_rows(ws,questions(ws,uid))


def question_for(ws,uid,qid):
    row=ws.get("questions",qid)
    if row.data["examination_id"]!=uid:
        missing()
    return row


def remove_children(ws,qid,tx):
    for row in options(ws,qid):
        ws.db.delete_row(DB,table("options"),row.id,transaction_id=tx)
    ws.get("question_marking",qid)
    ws.db.delete_row(DB,table("question_marking"),qid,transaction_id=tx)


def draft(ws,uid,tx):
    ws.db.update_row(DB,table("examinations"),uid,{"status":"draft"},transaction_id=tx)


def save_question(ws,uid,data,qid=None):
    exam=editable(ws,uid)
    if data.source_id:
        check_source(ws,exam.data["subject_id"],data.source_id,data.page)
    if qid:
        position=question_for(ws,uid,qid).data["position"]
    else:
        position=len(questions(ws,uid))+1
        if position>MAX_QUESTIONS:
            conflict("A paper can contain at most 15 questions.")
    content=data.model_dump(exclude={"options","correct","expected_answer","rubric"})
    with ws.transaction() as tx:
        draft(ws,uid,tx)
        if qid:
            remove_children(ws,qid,tx)
            ws.db.update_row(DB,table("questions"),qid,content,transaction_id=tx)
        else:
            qid=ID.unique()
            ws.create("questions",dict(content,examination_id=uid,position=position),qid,tx)
        correct=None
        for index,text in enumerate(data.options):
            option_id=ID.unique()
            ws.create("options",dict(question_id=qid,text=text,position=index,correct=False),option_id,tx)
            if index==data.correct:
                correct=option_id
        ws.create("question_marking",dict(question_id=qid,correct_option_id=correct,
                  expected_answer=data.expected_answer,rubric=data.rubric),qid,tx)
    return {**data.model_dump(),"id":qid,"position":position,"examination_id":uid}


@router.post(BASE+"/{uid}/questions",status_code=201)
def add(uid: str,data: Question,ws=Depends(student)):
    with writes:
        return save_question(ws,uid,data)


@router.patch(BASE+"/{uid}/questions/{qid}")
def update(uid: str,qid: str,data: Question,ws=Depends(student)):
    with writes:
        return save_question(ws,uid,data,qid)


@router.delete(BASE+"/{uid}/questions/{qid}")
def delete_question(uid: str,qid: str,ws=Depends(student)):
    with writes:
        editable(ws,uid)
        question_for(ws,uid,qid)
        rows=questions(ws,uid)
        with ws.transaction() as tx:
            draft(ws,uid,tx)
            remove_children(ws,qid,tx)
            ws.db.delete_row(DB,table("questions"),qid,transaction_id=tx)
            for pos,row in enumerate((r for r in rows if r.id!=qid),1):
                if row.data["position"]!=pos:
                    ws.db.update_row(DB,table("questions"),row.id,{"position":pos},transaction_id=tx)
        return {"message":"Question deleted."}


@router.put(BASE+"/{uid}/question-order")
def reorder(uid: str,data: Order,ws=Depends(student)):
    with writes:
        editable(ws,uid)
        rows=questions(ws,uid)
        if len(data.ids)!=len(rows) or set(data.ids)!={r.id for r in rows}:
            conflict("Provide each question ID exactly once.")
        with ws.transaction() as tx:
            draft(ws,uid,tx)
            for position,qid in enumerate(data.ids,1):
                ws.db.update_row(DB,table("questions"),qid,{"position":position},transaction_id=tx)
        return {"message":"Order saved."}


@router.delete(BASE+"/{uid}")
def delete(uid: str,ws=Depends(student)):
    with writes:
        editable(ws,uid,True)
        rows=questions(ws,uid)
        with ws.transaction() as tx:
            for row in rows:
                remove_children(ws,row.id,tx)
                ws.db.delete_row(DB,table("questions"),row.id,transaction_id=tx)
            ws.db.delete_row(DB,table("examinations"),uid,transaction_id=tx)
        return {"message":"Examination deleted."}
