import os

import pymupdf
from appwrite.exception import AppwriteException
from appwrite.services.tables_db import TablesDB
from appwrite.services.users import Users

from backend.config import client
from backend.documents import save_pdf, extract
from backend.examinations import Blueprint, Question, blueprint, save_question, questions, ready, validate
from backend.workspace import Workspace
from scripts.seed_demo import seed

COURSES = [
    ("Operating Systems","scheduling","FCFS","Round robin","FCFS serves processes in arrival order."),
    ("Computer Networks","routing","IP","HTTP","IP addresses identify destinations across networks."),
    ("Database Systems","indexing","B-tree","Stack","A B-tree keeps sorted keys in a balanced structure."),
    ("Data Structures","queues","FIFO","LIFO","A queue removes the earliest inserted item first."),
    ("Algorithms","sorting","Merge sort","Linear search","Merge sort combines ordered lists into a sorted result."),
    ("Digital Logic","Boolean algebra","AND","XOR","AND returns true only when both inputs are true."),
    ("Software Engineering","testing","Unit test","Load test","A unit test checks a small component in isolation."),
    ("Discrete Mathematics","graphs","Tree","Cycle","A tree is connected and contains no cycles."),
    ("Linear Algebra","matrices","Identity matrix","Zero matrix","Multiplication by an identity matrix preserves a vector."),
    ("Statistics","central tendency","Median","Range","The median is the middle value in sorted data."),
]


def fixture(course, topic, note):
    with pymupdf.open() as pdf:
        page=pdf.new_page()
        page.insert_text((72,72),course+" - "+topic,fontsize=16)
        page.insert_text((72,120),note)
        return pdf.tobytes()


def existing(ws,name,uid):
    try:
        return ws.get(name,uid)
    except Exception as exc:
        from backend.workspace import Problem
        if not isinstance(exc,Problem) or exc.status!=404:
            raise
        return None


def populate(ws, index, course):
    title,topic,answer,alternative,note=course
    subject,doc,exam=[f"mp-demo-{kind}-{index}" for kind in ("sub","pdf","exam")]
    if not existing(ws,"subjects",subject):
        ws.create("subjects",dict(name=title,description=note,status="active",code=f"DEMO{index:02}"),subject)
    if not existing(ws,"documents",doc):
        data=fixture(title,topic,note)
        save_pdf(ws,subject,dict(title=title+" notes",document_type="study_material"),
                 (f"{topic}.pdf",data,extract(data)),uid=doc)
    config=Blueprint(subject_id=subject,title=title+" practice paper",instructions="Answer all three questions.",
                     difficulty="medium",duration=30,total_marks=10,mcq_count=1,short_count=1,long_count=1,source_ids=[doc])
    if not existing(ws,"examinations",exam):
        ws.create("examinations",blueprint(ws,config),exam)
    paper=ws.get("examinations",exam)
    if paper.data["status"]=="ready":
        if validate(ws,paper):
            raise RuntimeError("Invalid existing demo examination")
        return
    items=[
        Question(type="mcq",topic=topic,marks=1,text="Which term matches this description? "+note,
                 options=[answer,alternative],correct=0,source_id=doc,page=1),
        Question(type="short",topic=topic,marks=3,text=f"Define {answer} in your own words.",
                 expected_answer=note,rubric="Award 2 marks for the main property and 1 for accurate terminology."),
        Question(type="long",topic=topic,marks=6,text=f"Use an example to contrast {answer} with {alternative}.",
                 expected_answer=note+f" Explain how the example differs from {alternative}.",
                 rubric="Award 2 marks for the definition, 2 for an example and 2 for a justified comparison."),
    ]
    saved=questions(ws,exam)
    if len(saved)>3 or any(row.data["text"]!=items[i].text for i,row in enumerate(saved)):
        raise RuntimeError("Demo question conflict")
    for item in items[len(saved):]:
        save_question(ws,exam,item)
    ready(exam,ws)


def run():
    if os.getenv("DEMO_ENABLED")!="true":
        raise SystemExit("Set DEMO_ENABLED=true in a designated demo project.")
    seed(Users(client()))
    db=TablesDB(client())
    for i,course in enumerate(COURSES,1):
        populate(Workspace(f"mockpaper-demo-{i}",db),i,course)
        print("Ready demo workspace",i,flush=True)


if __name__=="__main__":
    try:
        run()
    except AppwriteException as exc:
        raise SystemExit(f"Demo seed failed ({exc.code})") from None
