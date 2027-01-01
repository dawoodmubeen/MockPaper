# MockPaper

MockPaper is a student workspace for building practice exams from course materials. FastAPI serves the HTML, CSS and JavaScript frontend and the API on one origin. Appwrite Cloud provides Google authentication, TablesDB and private PDF storage. PyMuPDF extracts page text and renders printable papers.

## Project status

- **Sprint 1** — Google-only sign-in, session restoration, logout, profile editing, separate student and admin dashboards, and a paginated admin directory.
- **Sprint 2** — Subject management, private PDF upload and replacement, search and filters, dashboard counts, manual question authoring, readiness checks, preview, browser printing and PDF export.
- **Sprint 3 planned** — AI generation and evaluation, timed attempts, autosave and feedback. Three Python workers will generate MCQs, short questions and long questions, coordinating through a barrier with failure handling.

The live student workflow passed. A three-question paper was saved, marked ready, edited, revalidated and exported to a one-page PDF. The exported paper contained no grading keys. The browser print dialog timed out during automation. The live project has 13 tables, 80 columns, 27 indexes and a private PDF bucket. The remaining acceptance checks are live admin access, isolation between two accounts and opt-in demo seeding. See [Sprint 2 verification](docs/sprint-2-verification.md).

## Setup and Google authentication

Run the following from the repository root in PowerShell with Python 3.12. Use the branch containing the complete application.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
Copy-Item .env.example .env
notepad .env
```

1. In Appwrite Cloud, create or select a dedicated Free project. In Auth → Social providers → Google, enable Browser sign-in. Create a Google Cloud OAuth web client and register the exact redirect URI shown in Appwrite. Enter the client ID and secret in Appwrite only. Add a Web platform for 127.0.0.1 in the project overview. Disable other sign-in methods in Auth settings. Copy the regional API endpoint including /v1 and project ID from Settings. Use one shared TablesDB database. Set APPWRITE_DATABASE to its ID or keep mockpaper to create it. For an existing shared database, set TABLE_USERS and equivalent TABLE_* overrides to distinct namespaced IDs before setup.
2. Set APPWRITE_ENDPOINT, APPWRITE_PROJECT and APPWRITE_KEY in .env. For local HTTP only set COOKIE_SECURE=false. Keep ORIGIN=http://127.0.0.1:8000 and open that exact address. For deployment use HTTPS, COOKIE_SECURE=true and the exact public origin. Keep all keys in server-only configuration.
3. Create a temporary provisioning key with databases, tables, columns, indexes and buckets read and write scopes. Run the command below twice. Resolve reported conflicts in the Console before continuing. The script creates missing resources and waits for readiness. It preserves existing data.

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_appwrite
```

4. Replace APPWRITE_KEY with a runtime key scoped to sessions.write, users.read, rows.read, rows.write, files.read and files.write. Revoke the provisioning key when finished. Run the server and open http://127.0.0.1:8000.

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

## Deploy to Vercel

The repository includes a root FastAPI entry point, Python 3.12 configuration and a Vercel configuration that bundles the frontend. Deploy the whole repository as a FastAPI project. Use the repository root and leave build and output directory overrides empty. The homepage, static assets and API use the same HTTPS hostname.

1. Import the GitHub repository into Vercel and select the production branch containing these changes. For the current review build use `feature/mockpaper-ui`. After merging, use `main`.
2. In Project Settings → Environment Variables, set the following production values. Use the existing Appwrite project's values from the local configuration. Mark the runtime key sensitive. Never upload .env, .env.provision or the Google client secret.

| Variable | Production value |
| --- | --- |
| APPWRITE_ENDPOINT | Regional Appwrite endpoint ending in /v1 |
| APPWRITE_PROJECT | Existing Appwrite project ID |
| APPWRITE_KEY | Runtime API key with sessions.write, users.read, rows.read, rows.write, files.read and files.write |
| APPWRITE_DATABASE | mockpaper |
| APPWRITE_PDF_BUCKET | mockpaper-pdfs |
| ORIGIN | Exact production URL including https:// and without a trailing slash |
| COOKIE_SECURE | true |
| PDF_LIMIT_BYTES | 4000000 |
| PDF_PAGE_LIMIT | 30 |

3. Add the production hostname as a Web platform in Appwrite. Keep the Google Cloud redirect URI shown by Appwrite. The app's own callback is /api/auth/callback. For a custom domain, update both the Appwrite platform and ORIGIN, then redeploy. The server can use VERCEL_PROJECT_PRODUCTION_URL when ORIGIN is omitted. Preview deployments need their own exact origin and platform registration for OAuth.
4. Deploy and check /api/health, the home page, Google login, profile restoration, a small PDF upload and an examination export. Vercel defaults to a 4.5 MB function payload limit. The 4 MB PDF cap leaves space for multipart fields. Keep the provisioning script and demo seed local. The process-local authentication limiter and write lock are per instance. Multi-instance use requires shared coordination for strict rate and concurrent write guarantees.

[FastAPI deployment](https://vercel.com/docs/frameworks/backend/fastapi) · [Function limits](https://vercel.com/docs/functions/limitations) · [System variables](https://vercel.com/docs/environment-variables/system-environment-variables)

## Sprint 2

Use the final feature branch for all three features. See the [API and setup guide](docs/sprint-2.md) and [verification checklist](docs/sprint-2-verification.md). For an existing project, leave the runtime key in .env and save the provisioning key as APPWRITE_KEY in .env.provision, then run the setup command above. Both files are ignored by Git. Remove the temporary file after verification.

Ownership placeholders pending team assignments

- Subjects — [Member 1]
- Documents — [Member 2]
- Examinations — [Member 3]

Sprint 1 contributions

- Foundation and schema — [Member 1]
- Authentication and security — [Member 2]
- Profiles, roles and frontend — [Member 3]
