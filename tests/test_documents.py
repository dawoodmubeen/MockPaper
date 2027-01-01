import pymupdf
import pytest
from appwrite.exception import AppwriteException

from backend import documents
from tests.test_workspace import env


def pdf(text="Operating systems",encrypted=False):
    with pymupdf.open() as doc:
        page=doc.new_page()
        if text:
            page.insert_text((72,72),text)
        if encrypted:
            return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,user_pw="sample",owner_pw="sample")
        return doc.tobytes()


class Files:
    def __init__(self):
        self.files={}

    def create_file(self,bucket,uid,file,permissions):
        assert permissions==[]
        self.files[uid]=file.data

    def delete_file(self,bucket,uid):
        del self.files[uid]

    def get_file_view(self,bucket,uid):
        return self.files[uid]


@pytest.fixture
def files(monkeypatch):
    storage=Files()
    monkeypatch.setattr(documents,"client",lambda:None)
    monkeypatch.setattr(documents,"Storage",lambda _:storage)
    return storage


def upload(browser, content):
    return browser.post("/api/documents",data={"subject_id":"subject","title":"Lecture","document_type":"syllabus"},
                        files={"file":("course.pdf",content,"application/pdf")})


@pytest.mark.parametrize("content",[b"",b"broken",b"%PDF-1.7\ninvalid",pdf(""),pdf(encrypted=True)])
def test_invalid(env,content):
    browser,db,_=env
    db.create_row("db","subjects","subject",dict(owner_id="first",status="active"))
    assert upload(browser,content).status_code==422


def test_pdf_limits(monkeypatch):
    monkeypatch.setattr(documents,"PDF_LIMIT",10)
    with pytest.raises(documents.Problem) as exc:
        documents.extract(pdf())
    assert exc.value.status==413


def test_demo_rerun(env,files):
    from scripts.seed_workspace import populate, COURSES
    from backend.workspace import Workspace
    ws=Workspace("mockpaper-demo-1",env[1])
    for _ in range(2):
        populate(ws,1,COURSES[0])
    assert len(files.files)==1
    assert len(env[1].data["questions"])==3
    assert len(env[1].data["question_marking"])==3
    assert env[1].data["examinations"]["mp-demo-exam-1"].data["status"]=="ready"


def test_replacement(env,files,monkeypatch):
    browser,db,actor=env
    db.create_row("db","subjects","subject",dict(owner_id="first",status="active"))
    result=upload(browser,pdf())
    assert result.status_code==201
    doc=result.json()
    assert "storage_file_id" not in doc
    path="/api/documents/"+doc["id"]
    assert next(iter(db.data["document_pages"].values())).data["text"]=="Operating systems"
    actor.id="other"
    assert browser.get(path+"/file").status_code==404
    assert upload(browser,pdf()).status_code==404
    actor.id="first"
    assert browser.patch(path,json=dict(title="Notes",document_type="study_material")).status_code==200
    old=browser.get(path+"/file").content
    def replace(content):
        return browser.put(path+"/file",files={"file":("new.pdf",content,"application/pdf")})
    assert replace(b"bad").status_code==422
    original=db.create_row
    def fail(*args,**kw):
        if args[1]=="document_pages":
            raise AppwriteException("sensitive",500)
        return original(*args,**kw)
    monkeypatch.setattr(db,"create_row",fail)
    assert replace(pdf("New content")).status_code==503
    assert browser.get(path+"/file").content==old
    assert len(files.files)==1
    monkeypatch.setattr(db,"create_row",original)
    assert replace(pdf("Updated")).status_code==200
    assert browser.get(path+"/file").content!=old
    assert len(files.files)==1
    assert browser.delete(path).status_code==200
    assert not files.files and not db.data["document_pages"]
