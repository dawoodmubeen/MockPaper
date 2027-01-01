# Appwrite grants

| Resource | Table grants | Row security | Row grants |
| --- | --- | --- | --- |
| users | None | Enabled | Read for user matching the row ID |
| subjects, documents, examinations | None | Disabled | None |
| questions, options, attempts, answers, results, generation_jobs | None | Disabled | None |

The setup script checks table grants and existing column and index definitions. The users primary ID enforces uniqueness. Answers have a unique attempt/question index and results a unique attempt index. See scripts/schema.py for reference indexes and types.

Frontend routing controls navigation. FastAPI checks authenticated identity on every protected operation and uses the server-controlled admin label for /api/admin/users. All other users are students. The privileged client bypasses row permissions, so profile lookup and updates always use the authenticated ID and an explicit field allowlist. The admin directory returns ID, email and role only. Use a dedicated project because this directory covers the project's Auth users.
