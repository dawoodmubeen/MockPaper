# Sprint 2 verification

Run python -m pytest -q. Routine tests use an in-memory TablesDB and Storage double, real PyMuPDF parsing and FastAPI TestClient. The isolated browser smoke test used the real frontend with a test identity, a generated PDF and the in-memory database. It exercised subject creation, extraction, examination configuration, a marked MCQ, validation, ready status and author preview.

## Live checklist

1. Run provisioning twice and check all 13 tables and the private bucket. Verify the runtime scopes from the README.
2. In a designated test project run the seed script twice. Check 10 users, profiles, subjects, documents and examinations, 30 questions and marking records, and 20 options.
3. Sign in with Google. Create a subject and search by name with status and date filters. Upload a readable PDF. Check preview, download and replacement. Try an invalid replacement and verify the previous PDF remains readable.
4. Configure a paper with a source document. Add all three question types, reorder and validate. Confirm exact errors for incorrect counts and marks. Mark ready and preview. Reload and edit a question to return to draft.
5. Confirm referenced documents and subjects with dependents cannot be deleted. Check archive and restore. Confirm dashboard totals after mutations.
6. Use a second student to check direct IDs for subjects, files and authoring data. Verify an admin can list users but cannot open either student's workspace. Check Appwrite grants separately from FastAPI authorization.
