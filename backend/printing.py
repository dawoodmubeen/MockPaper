from html import escape
from io import BytesIO

import pymupdf
from fastapi import Depends, Response

from backend.examinations import BASE, questions, options
from backend.workspace import student, router
from backend.documents import parse_lock


def printable(exam, rows):
    title=escape(exam["title"])
    instructions=escape(exam.get("instructions") or "")
    html=[f"<h1>{title}</h1>",f"<p>{exam['duration']} minutes · {exam['total_marks']} marks</p>",
          f"<p>{instructions}</p>"]
    for row,choices in rows:
        marks=row["marks"]
        unit="mark" if marks==1 else "marks"
        html.append(f"<h3>{row['position']}. {escape(row['text'])} ({marks}&nbsp;{unit})</h3>")
        for i,choice in enumerate(choices):
            html.append(f"<p>{chr(65+i)}. {escape(choice)}</p>")
        if not choices:
            html.extend("<p class='line'>&nbsp;</p>" for _ in range(3 if row["type"]=="short" else 6))
    css="""body {font-family:sans-serif; font-size:11pt; color:#151625}
    h1 {font-size:21pt} h3 {font-size:12pt; margin-top:16pt}
    p {margin:6pt 0} .line {border-bottom:1px solid #bdbdbd; margin:0; padding-top:10pt}"""
    with parse_lock:
        output=BytesIO()
        writer=pymupdf.DocumentWriter(output)
        page=pymupdf.paper_rect("a4")
        box=page+(42,42,-42,-42)
        story=pymupdf.Story(html="".join(html),user_css=css)
        more=True
        while more:
            device=writer.begin_page(page)
            more,filled=story.place(box)
            story.draw(device)
            writer.end_page()
        writer.close()
        return output.getvalue()


@router.get(BASE+"/{uid}/print.pdf")
def paper_pdf(uid: str,ws=Depends(student)):
    exam=ws.get("examinations",uid)
    rows=[(row.data,[opt.data["text"] for opt in options(ws,row.id)]) for row in questions(ws,uid)]
    return Response(printable(exam.data,rows),media_type="application/pdf",
                    headers={"Content-Disposition":'attachment; filename="MockPaper.pdf"'})
