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

## Sprint 2 — Core Features, UI Redesign & Vercel Deployment

Sprint 2 completes all three core features end-to-end (Screen → FastAPI → Appwrite Cloud):

1. **Subjects** (`/api/subjects`): Full CRUD, archive/restore, dependency-aware deletion, search & date/status filters.
2. **Documents & PDF Extraction** (`/api/documents`): Private Appwrite Storage PDF upload (`mockpaper_pdfs`), PyMuPDF text extraction (`document_pages`), protected PDF preview/download (`/api/documents/{id}/file`), metadata editing, safe PDF replacement, and deletion restrictions.
3. **Examinations & Manual Question Editor** (`/api/examinations`): Paper configuration, manual MCQ/short/long question authoring with protected `question_marking`, question reordering (`/question-order`), readiness validation (`/validate`, `/ready`), and deletion protection.
4. **UI/UX & Appwrite Web SDK**: Redesigned responsive interface using Space Grotesk, centralized CSS design tokens (`frontend/style.css`), sticky header with mobile drawer, footer, Google OAuth landing page, and `frontend/appwrite.js` startup `client.ping()`.

### Seeding Demo Data

To populate 10 demo users, 10 subjects, 10 PDF documents, 10 examinations, and 30 questions with options and marking data in a test project:

```powershell
$env:DEMO_ENABLED = "true"
.\.venv\Scripts\python.exe -m scripts.seed_demo
Remove-Item Env:DEMO_ENABLED
```

### Vercel Deployment

A `vercel.json` configuration is included at the repository root pointing to `backend/main.py`. Configure the following Environment Variables in Vercel:

- `APPWRITE_ENDPOINT=https://sgp.cloud.appwrite.io/v1`
- `APPWRITE_PROJECT=6b37c396003b4f74eb98`
- `APPWRITE_KEY=<runtime key with sessions.write, users.read, rows.read, rows.write, files.read, files.write>`
- `APPWRITE_DATABASE=mockpaper`
- `APPWRITE_BUCKET=mockpaper_pdfs`
- `ORIGIN=https://<your-vercel-domain>.vercel.app`
- `COOKIE_SECURE=true`

Also add your Vercel domain under **Appwrite Console → Overview → Platforms → Web** for OAuth redirects.

### Team Ownership

- **Subjects & Dashboard** — [Member 1]
- **Documents & PDF Extraction** — [Member 2]
- **Examinations, Question Editor & UI Redesign** — [Member 3]
