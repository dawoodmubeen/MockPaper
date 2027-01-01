# MockPaper — AI Examination Generator and Evaluator

MockPaper is a web-based academic platform built to help students prepare for examinations by organizing their courses, uploading syllabus and past-paper PDFs, and authoring structured practice examinations.

---

## Project Overview

Students often struggle to turn scattered lecture notes, syllabi, and past papers into realistic exam practice. MockPaper brings everything into one private workspace:

- **Subject Management:** Create, edit, archive, and organize subjects with course codes and descriptions.
- **Document Management & PDF Extraction:** Upload text-based PDFs (syllabi, past papers, study materials) to private cloud storage, automatically extract page-by-page text, preview/download securely, and replace or update files.
- **Examination Authoring:** Configure practice papers with difficulty level, duration, total marks, and question counts (MCQs, short questions, and long questions), add questions manually with marking rubrics, validate completeness, and mark papers ready.
- **Search, Filtering & Dashboard:** Search across subjects, documents, and examinations, combine multiple filters, and view real-time counts from the database on the student dashboard.
- **Role-Based Access & Authentication:** Google OAuth sign-in with persistent sessions, student and admin roles, profile management, and strict per-user data isolation.

---

## Technology Stack

- **Backend:** Python, FastAPI
- **Frontend:** HTML, CSS (Space Grotesk design system), Vanilla JavaScript (ES Modules)
- **Database, Auth & Storage:** Appwrite Cloud (Authentication, TablesDB, Private Storage)
- **PDF Processing:** PyMuPDF
- **Hosting:** Vercel

---

## Core Features (Sprint 1 & Sprint 2)

### 1. Authentication & User Profiles
- Sign in with Google via Appwrite OAuth.
- Persistent session cookies across page refreshes and clean sign-out.
- Student and Admin role separation (`student` workspace vs. `admin` user directory).
- View and edit profile details (display name, institution, study level, bio).

### 2. Subject Management
- Create, view, edit, archive, and restore subjects.
- Search by name/description and filter by status or date range.
- Dependency-aware deletion (prevents deleting subjects that still contain documents or examinations).

### 3. Document Management & PDF Text Extraction
- Upload text-based PDFs (validated for file type, size, page count, encryption, and readable text).
- Automatic page-by-page text extraction stored in `document_pages`.
- Protected PDF preview/download, metadata editing, safe file replacement, and reference-checked deletion.

### 4. Examination Configuration & Manual Question Editor
- Configure examination title, subject, instructions, difficulty, duration, total marks, and question distribution.
- Add, view, reorder, and delete MCQs (with unique options and single correct answer), short questions, and long questions (with expected answers and marking rubrics).
- Readiness validation checks question counts, total marks, and marking completeness before marking a paper `ready`.

### 5. Planned for Sprint 3
- AI-assisted question generation from extracted PDF text using concurrent worker threads (MCQs, short, and long questions) with barrier synchronization.
- Timed examination attempts, answer auto-saving, and automated evaluation with topic-wise feedback.

---

## Team Members & Contributions

| Member | Responsibilities |
| :--- | :--- |
| **Dawood Mubeen** | Backend architecture, FastAPI & Appwrite Cloud integration, Authentication & Security, Document management & PDF extraction, Vercel deployment, and UI/UX redesign |
| **Daniyal Murtaza** | Database schema & relationships, Subject management, Examination configuration & manual question editor, Search/filtering, Dashboard integration, and Testing |
