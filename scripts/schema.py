# Positive sizes are varchar lengths. A trailing ? marks optional fields.
TABLES = {
    "users": dict(display_name=128, institution=160, study_level=80, bio=500, demo=bool),
    "subjects": {"owner_id":36, "name":160, "description":1000, "status":32, "code?":32},
    "documents": {"owner_id":36, "subject_id":36, "title":160, "document_type":32, "storage_file_id":36,
                  "extraction_status":32, "filename?":255, "content_type?":48, "file_size?":int,
                  "page_count?":int, "extraction_error?":500},
    "document_pages": dict(owner_id=36, document_id=36, page_number=int, text="text"),
    "file_cleanup": dict(owner_id=36, file_id=36),
    "examinations": dict(owner_id=36, subject_id=36, title=160, difficulty=32, duration=int, total_marks=int, status=32),
    "questions": dict(examination_id=36, type=32, topic=160, text=8000, marks=int),
    "options": dict(question_id=36, text=2000, correct=bool),
    "attempts": {"student_id":36, "examination_id":36, "start_time":"datetime", "deadline":"datetime", "submission_time?":"datetime", "status":32},
    "answers": {"attempt_id":36, "question_id":36, "selected_option_id?":36, "response?":8000, "review":bool},
    "results": dict(attempt_id=36, obtained_marks=float, maximum_marks=int, feedback=8000, evaluation_status=32),
    "generation_jobs": {"owner_id":36, "examination_id":36, "state":32, "progress":int, "error_summary?":500},
}

INDEXES = {
    "subjects": [("owner_id",), ("owner_id","status"), ("name",), ("description",)],
    "documents": [("owner_id",), ("subject_id",), ("owner_id","subject_id","document_type"), ("title",), ("storage_file_id",)],
    "document_pages": [("document_id","page_number")],
    "file_cleanup": [("file_id",)],
    "examinations": [("owner_id",), ("subject_id",)],
    "questions": [("examination_id",)],
    "options": [("question_id",)],
    "attempts": [("student_id",), ("examination_id",)],
    "answers": [("attempt_id", "question_id")],
    "results": [("attempt_id",)],
    "generation_jobs": [("owner_id",), ("examination_id",)],
}
