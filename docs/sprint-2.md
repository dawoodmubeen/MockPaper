# Sprint 2 workspace

Use the existing Appwrite Cloud TablesDB database with Python SDK 29.1.0. Install requirements and run scripts.setup_appwrite as in the README. The migration adds columns and indexes to existing tables and creates document_pages, file_cleanup and question_marking. It checks existing definitions before use. New fields on existing tables are nullable for compatibility. Application validation requires the fields on new records. Existing options.correct is always false on new writes. The only authoritative answer key lives in question_marking.

The private mockpaper-pdfs bucket accepts PDFs up to 5,000,000 bytes. The backend defaults to 30 pages and 60 KB of UTF-8 text per page. PDF_LIMIT_BYTES and PDF_PAGE_LIMIT may lower these limits. The page limit may be raised to 40. A single parser lock serializes PyMuPDF work on FastAPI's synchronous worker path. Scanned and encrypted PDFs require a different source. Uploads use multipart forms. Limit request bodies at the reverse proxy as well.

## API

All calls use the authenticated student session. Send X-MockPaper: 1 and the exact Origin on mutations. The API returns code and message on errors, with optional fields. List responses use items and next_cursor. Pass cursor to fetch the next 20 records. Sorting uses creation time and ID descending. Search uses Appwrite full-text tokenization and requires 3–100 characters. Results can depend on stop words and token boundaries.

| Path under /api | Operations |
| --- | --- |
| dashboard | GET active subjects, uploaded documents, draft and ready papers, three recent entries per group |
| subjects | GET q, status, start, end in UTC dates. POST name, code, description, status |
| subjects/{id} | GET with related records. PATCH subject fields. DELETE only when no dependencies exist |
| documents | GET q, subject_id, document_type. POST multipart subject_id, title, document_type and file |
| documents/{id} | GET metadata. PATCH title and document_type. DELETE when unreferenced |
| documents/{id}/file | GET inline or download=true. PUT multipart file for replacement |
| examinations | GET q, subject_id, difficulty, status. POST blueprint |
| examinations/{id} | GET blueprint. PATCH blueprint, returning to draft. DELETE only without attempts |
| examinations/{id}/status | POST status archived or draft |
| examinations/{id}/questions | GET authoring data. POST question |
| examinations/{id}/questions/{question_id} | PATCH question. DELETE question |
| examinations/{id}/question-order | PUT ids in desired order |
| examinations/{id}/validate | POST to retrieve errors |
| examinations/{id}/ready | POST to validate and mark ready |

Subject name, code and description limits are 160, 32 and 1000 characters. Subjects default to active. Documents use syllabus, past_paper or study_material. A blueprint includes subject_id, title, instructions, difficulty, duration, total_marks, mcq_count, short_count, long_count and optional source_ids. Difficulty is easy, medium or hard. Use 1–300 minutes, 1–1000 integer marks, 1–15 total questions and up to ten source documents. Questions require type, topic, text and marks. MCQs take 2–4 options and a zero-based correct index. Short and long types require expected_answer and rubric. Supply optional source_id and page together or source_id alone.

The dashboard excludes archived subjects and papers. Document counts include all uploaded documents, including those in archived subjects. A paper's author preview omits grading fields. The questions endpoint is for the owner only. Future attempt delivery must use a separate projection.

## Consistency and limitations

FastAPI verifies plain reference IDs and ownership. Use a single server process for the current write lock. Multi-instance deployment needs distributed coordination. Appwrite transactions keep page and question changes atomic within the Free plan's 100-operation cap. The 15-question limit keeps full paper deletion within that cap. Files use a cleanup journal across Storage and TablesDB. Stop uploads before running python -m scripts.retry_cleanup. The script checks recorded file IDs against live references before removal. A document in a subject with more than 100 papers requires manual reference review before replacement or deletion.

## Demo setup

Use a designated test project with the same schema. Set DEMO_ENABLED=true locally. Use a temporary key with users.read, users.write, rows.read, rows.write, files.read and files.write. Run

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_workspace
```

Run twice to verify idempotency. The ten mockpaper-demo-* users each own one mp-demo-* subject, private PDF and ready paper with three questions, two options and three grading records. PDF fixtures are created with PyMuPDF. Demo users lack password login. Restore the runtime key and disable DEMO_ENABLED afterward.

## Sprint 3

Use pages_for for ordered page text, Blueprint for the requested counts and validate for paper checks. Persist generation jobs through the owner-scoped workspace repository. Three Python workers will generate MCQs, short and long questions. A barrier with a timeout will coordinate completion. On worker failure, abort the barrier, join all workers, record a safe error summary and keep the paper in draft. Publish only validated results. Timed attempts, autosave, AI evaluation and feedback remain future work.
