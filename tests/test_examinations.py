from tests.test_workspace import env

EXAM = dict(subject_id="subject",title="Scheduling",difficulty="medium",duration=60,total_marks=5,
            mcq_count=1,short_count=1,long_count=0)
MCQ = dict(type="mcq",topic="Queues",text="Which is FIFO?",marks=1,options=["FCFS","SJF"],correct=0)
SHORT = dict(type="short",topic="Queues",text="Explain FIFO",marks=4,expected_answer="Arrival order",rubric="2 points per fact")


def test_authoring(env):
    browser,db,actor=env
    db.create_row("db","subjects","subject",dict(owner_id="first",status="active"))
    base="/api/examinations"
    for bad in (dict(duration=0),dict(mcq_count=-1),dict(mcq_count=0,short_count=0),dict(source_ids=["missing"])):
        assert browser.post(base,json=dict(EXAM,**bad)).status_code in (422,404)
    saved=browser.post(base,json=EXAM)
    assert saved.status_code==201
    uid=saved.json()["id"]
    path=base+"/"+uid
    questions=path+"/questions"
    assert browser.post(path+"/ready").status_code==409
    for invalid in (dict(options=["FCFS"," fcfs "]),dict(correct=2),dict(marks=0)):
        assert browser.post(questions,json=dict(MCQ,**invalid)).status_code==422
    assert browser.post(questions,json=dict(SHORT,rubric="")).status_code==422
    a=browser.post(questions,json=MCQ).json()
    b=browser.post(questions,json=dict(SHORT,marks=3)).json()
    assert "Marks" in browser.post(path+"/ready").json()["message"]
    assert browser.patch(questions+"/"+b["id"],json=SHORT).status_code==200
    assert browser.put(path+"/question-order",json={"ids":[b["id"],a["id"]]}).status_code==200
    assert browser.get(questions).json()[0]["id"]==b["id"]
    assert browser.post(path+"/ready").json()["status"]=="ready"
    assert browser.get("/api/dashboard").json()["ready"]["count"]==1
    import pymupdf
    response=browser.get(path+"/print.pdf")
    assert response.status_code==200
    with pymupdf.open(stream=response.content,filetype="pdf") as paper:
        text=" ".join(page.get_text() for page in paper)
    assert "FCFS" in text and "Explain FIFO" in text
    assert "Arrival order" not in text and "2 points per fact" not in text
    assert len(browser.get(base+"?q=Scheduling&difficulty=medium&status=ready&subject_id=subject").json()["items"])==1
    actor.id="other"
    assert browser.get(questions).status_code==404
    assert browser.get(path+"/print.pdf").status_code==404
    assert browser.post(questions,json=MCQ).status_code==404
    actor.id="first"
    assert browser.patch(questions+"/"+a["id"],json=MCQ).status_code==200
    assert browser.get(path).json()["status"]=="draft"
    assert browser.delete(questions+"/"+a["id"]).status_code==200
    assert not db.data["options"]
    db.create_row("db","attempts","attempt",dict(examination_id=uid))
    assert browser.delete(path).status_code==409
    assert browser.post(path+"/status",json={"status":"archived"}).status_code==200
    db.delete_row("db","attempts","attempt")
    assert browser.delete(path).status_code==200
    assert not db.data["question_marking"] and not db.data["questions"]


def test_sources(env):
    browser,db,actor=env
    db.create_row("db","subjects","subject",dict(owner_id="first",status="active"))
    db.create_row("db","documents","doc",dict(owner_id="first",subject_id="elsewhere",extraction_status="ready",page_count=1))
    base="/api/examinations"
    assert browser.post(base,json=dict(EXAM,source_ids=["doc"])).status_code==409
    db.data["documents"]["doc"].data["subject_id"]="subject"
    uid=browser.post(base,json=dict(EXAM,source_ids=["doc"])).json()["id"]
    assert browser.post(base+"/"+uid+"/questions",json=dict(MCQ,source_id="doc",page=2)).status_code==409
    assert browser.delete("/api/documents/doc").status_code==409
