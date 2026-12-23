# MockPaper

# MockPaper – AI Examination Generator and Evaluator

**Project Description:**

MockPaper is an AI-powered web application designed to help students prepare for examinations by automatically generating personalized practice papers from their course syllabus, study materials, and past examination papers.

Students can upload their syllabus and past papers, select the difficulty level, and specify the total marks and examination duration. The system analyzes the uploaded material and generates a structured examination containing MCQs, short questions, and long questions while ensuring topic coverage and minimizing duplicate questions.

Students can attempt the generated examination through an interactive interface with a countdown timer, question navigation, answer auto-saving, and submission functionality. After submission, the system automatically evaluates MCQs and uses AI to assess descriptive answers against expected answers and marking criteria. It then provides marks, explanations, topic-wise performance, and recommendations for improvement.

**Operating System Concepts:**

- **Multithreading:** Three separate threads generate MCQs, short questions, and long questions concurrently.
- **Barrier Synchronization:** The system waits for all three threads to finish before combining the generated questions into the final examination.

**Technologies:** Python, FastAPI, HTML, CSS, JavaScript, SQLite, PyMuPDF, and Gemini/Groq AI API.

**Objective:** To make examination preparation easier, more personalized, and more effective through AI-powered question generation and automated evaluation.
