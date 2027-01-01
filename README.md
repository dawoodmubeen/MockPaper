# MockPaper

# MockPaper – AI Examination Generator and Evaluator

**Project Description:**

MockPaper is an AI-powered web application designed to help students prepare for examinations by automatically generating personalized practice papers from their course syllabus, study materials, and past examination papers.

Students can upload their syllabus and past papers, select the difficulty level, and specify the total marks and examination duration. The system analyzes the uploaded material and generates a structured examination containing MCQs, short questions, and long questions while ensuring topic coverage and minimizing duplicate questions.

Students can attempt the generated examination through an interactive interface with a countdown timer, question navigation, answer auto-saving, and submission functionality. After submission, the system automatically evaluates MCQs and uses AI to assess descriptive answers against expected answers and marking criteria. It then provides marks, explanations, topic-wise performance, and recommendations for improvement.

**Operating System Concepts:**

- **Multithreading:** Three separate threads generate MCQs, short questions, and long questions concurrently.
- **Barrier Synchronization:** The system waits for all three threads to finish before combining the generated questions into the final examination.

**Technologies:** Python, FastAPI, HTML, CSS, JavaScript, Appwrite Cloud, and planned PyMuPDF and AI services.

## Sprint 1

Run the following from the repository root in PowerShell with Python 3.12. Use the final feature branch for the complete application.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
Copy-Item .env.example .env
notepad .env
```

1. In Appwrite Cloud, create or select a dedicated Free project. In Auth → Social providers → Google, enable Browser sign-in. Create a Google Cloud OAuth web client and register the exact redirect URI shown in Appwrite. Enter the client ID and secret in Appwrite only. Add a Web platform for 127.0.0.1 in the project overview. Disable other sign-in methods in Auth settings. Copy the regional API endpoint including /v1 and project ID from Settings. Use one shared TablesDB database. Set APPWRITE_DATABASE to its ID or keep mockpaper to create it. For an existing shared database, set TABLE_USERS and equivalent TABLE_* overrides to distinct namespaced IDs before setup.
2. Set APPWRITE_ENDPOINT, APPWRITE_PROJECT and APPWRITE_KEY in .env. For local HTTP only set COOKIE_SECURE=false. Keep ORIGIN=http://127.0.0.1:8000 and open that exact address. For deployment use HTTPS, COOKIE_SECURE=true and the exact public origin. Keep all keys in server-only configuration.
3. Create a temporary provisioning key with databases, tables, columns and indexes read and write scopes. Run the command below twice. Resolve reported conflicts in the Console before continuing. The script creates missing resources and waits for readiness. It preserves existing data.

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_appwrite
```

4. Replace APPWRITE_KEY with a runtime key scoped to sessions.write, users.read, rows.read and rows.write. Revoke the provisioning key when finished. Run the server and open http://127.0.0.1:8000.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

5. Select Continue with Google. The first successful sign-in provisions the student profile. For the first admin, verify the intended account and its ID in Auth → Users. In another PowerShell window use a temporary users.read and users.write key through process configuration. The command preserves existing labels and can be repeated. Refresh the browser to load the new role.

```powershell
$env:APPWRITE_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Temporary key' -AsSecureString)).Password
.\.venv\Scripts\python.exe -m scripts.bootstrap_admin VERIFIED_USER_ID
Remove-Item Env:APPWRITE_KEY
```

See [permissions](docs/permissions.md), [verification](docs/sprint-1-verification.md) and the [SRS amendment](docs/architecture.md).

Appwrite Python SDK 29.1.0 targets Cloud 2.7.x. TablesDB uses tables, columns, rows and indexes. The Free plan allows one database with 500K reads and 250K writes per month. Check [pricing](https://appwrite.io/pricing), [free plan](https://appwrite.io/docs/advanced/billing/free) and [key scopes](https://appwrite.io/docs/advanced/platform/api-keys) before deployment. Profiles are created once and the admin directory uses cursor pagination without a total count.

## Sprint 2 — Core Features & Vercel Deployment

Sprint 2 completes all three core features end-to-end (Screen → FastAPI → Appwrite Cloud):

1. **Subjects** (`/api/subjects`): CRUD, archive/restore, dependency-aware deletion, search & date/status filters.
2. **Documents & PDF Extraction** (`/api/documents`): Private Appwrite Storage PDF upload, PyMuPDF text extraction (`document_pages`), protected PDF preview/download, metadata editing, safe PDF replacement, and deletion restrictions.
3. **Examinations & Manual Question Editor** (`/api/examinations`): Paper configuration, manual MCQ/short/long question authoring with protected `question_marking`, question reordering, readiness validation, and author preview.

### Vercel Deployment

A `vercel.json` configuration is included at the repository root pointing to `backend/main.py`. Set `APPWRITE_ENDPOINT`, `APPWRITE_PROJECT`, `APPWRITE_KEY`, `APPWRITE_DATABASE`, `APPWRITE_BUCKET`, `ORIGIN`, and `COOKIE_SECURE=true` in Vercel Environment Variables.

### Team Ownership

- **Subjects** — [Member 1]
- **Documents & PDF Extraction** — [Member 2]
- **Examinations & Question Editor** — [Member 3]
