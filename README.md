<div align="center">

# 🎓 Paavai Result Portal

### AI-Assisted Academic Result Management System
**Built by UATS — Unified Automations & Tech Solutions**

[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0.3-black?logo=flask)](https://flask.palletsprojects.com)
[![SQLite](https://img.shields.io/badge/SQLite-Database-green?logo=sqlite)](https://sqlite.org)
[![ReportLab](https://img.shields.io/badge/ReportLab-PDF%20Engine-orange)](https://www.reportlab.com)
[![License](https://img.shields.io/badge/License-MIT-purple)](LICENSE)

> A production-grade academic result management portal for engineering colleges — featuring OCR-powered result ingestion, batch imports, GPA tracking, and auto-generated PDF transcripts.

</div>

---

## ✨ Features

| Feature | Description |
|---|---|
| 🔐 **Admin Authentication** | Secure session-based login for department admins |
| 🗂️ **Batch Management** | Create, manage & delete academic batches (year-wise) |
| 👨‍🎓 **Student Registry** | Register students with reg. numbers, track GPA/CGPA |
| 📄 **OCR Result Upload** | Extract subject grades from scanned result PDFs or images |
| 📦 **Batch PDF Import** | Parse Anna University-style result PDFs and bulk-import hundreds of records in one click |
| 🔁 **Duplicate Handling** | Skip or Replace mode when re-importing results for a semester |
| 📊 **Dashboard Analytics** | Total students, batches, results & arrear count at a glance |
| 🧾 **PDF Transcript Generator** | Auto-generate student transcripts as downloadable PDFs |
| ✏️ **Inline Editing** | Edit individual student details or result entries directly |

---

## 🧠 Tech Stack

```
Backend     →  Python 3.12 + Flask 3.0
Database    →  SQLite (via sqlite3)
PDF Parsing →  pdfplumber + PyMuPDF (fitz)
OCR Engine  →  pytesseract + Pillow
PDF Output  →  ReportLab 4.2
Frontend    →  Jinja2 Templates + Bootstrap (base.html)
Deploy      →  Gunicorn via wsgi.py
```

---

## 📁 Project Structure

```
result final/
├── app.py                        # Core Flask application & all routes
├── wsgi.py                       # WSGI entry point for production
├── requirements.txt              # Python dependencies
├── database.db                   # SQLite database (auto-created)
│
├── utils/
│   ├── ocr_parser.py             # OCR extraction from images & PDFs
│   ├── batch_result_parser.py    # Anna University batch PDF parser
│   ├── bulk_parser.py            # Bulk student CSV/text import parser
│   └── pdf_gen.py                # Transcript PDF generator (ReportLab)
│
└── templates/
    ├── login.html                # Admin login page
    ├── dashboard.html            # Stats overview
    ├── batches.html              # Batch list & creation
    ├── students.html             # Student list per batch
    ├── student_profile.html      # Individual student result view
    ├── upload_document.html      # OCR document upload
    ├── upload_preview.html       # Parsed result preview before saving
    ├── batch_result_import.html  # Batch PDF import form
    ├── batch_result_preview.html # Batch parse preview & confirmation
    ├── bulk_import.html          # Bulk student registration
    ├── edit_result.html          # Edit a single result entry
    └── edit_student.html         # Edit student profile
```

---

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/IrfanCodesPro/paavai-result-portal.git
cd paavai-result-portal
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

> **Note:** `pytesseract` requires Tesseract-OCR installed on the system.
> - Ubuntu: `sudo apt install tesseract-ocr`
> - Windows: [Download installer](https://github.com/UB-Mannheim/tesseract/wiki)

### 4. Run the Application

```bash
python app.py
```

Visit `http://127.0.0.1:5000` in your browser.

**Default Admin Credentials:**
```
Username: IOT
Password: ADMIN
```

---

## 📸 Workflow Overview

```
Admin Login
    │
    ▼
Dashboard (Stats Overview)
    │
    ├──► Manage Batches → Create / Delete academic batches
    │
    ├──► Student Registry → Add students, view GPA/CGPA, download transcripts
    │
    ├──► Upload Result (OCR) → Upload scanned PDF/image → auto-parse grades
    │
    └──► Batch Result Import → Upload Anna University result PDF
              │
              ▼
         Preview parsed data (students, subjects, grades)
              │
              ▼
         Confirm import (Skip duplicates / Replace mode)
              │
              ▼
         GPA & CGPA auto-updated in DB ✓
```

---

## 🧾 PDF Transcript Generation

Each student gets a downloadable academic transcript in PDF format, auto-generated using **ReportLab**, containing:

- Student name, register number, batch
- Semester-wise subject table with grades
- GPA & CGPA summary

```
GET /students/<student_id>/transcript   →   Downloads <reg_no>_transcript.pdf
```

---

## 🔒 Security Notes

- Change the `app.secret_key` in `app.py` before deploying to production.
- Update default admin credentials from the source or implement a proper user management table.
- Enable HTTPS behind a reverse proxy (Nginx) in production.

---

## 🛠️ Production Deployment (Gunicorn)

```bash
pip install gunicorn
gunicorn --bind 0.0.0.0:8000 wsgi:app
```

---

## 👨‍💻 Built By

<div align="center">

**Irfan S** — Software & AI/ML Lead, UATS  
**Mohammed Asif S** — Developer, UATS  
**Shakil Bharathi M** — Founder & CEO, UATS

> *UATS — Unified Automations & Tech Solutions*  
> *Paavai Engineering College, Anna University, Tamil Nadu*

</div>

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

<div align="center">
  <sub>Made with ❤️ by UATS for Paavai Engineering College</sub>
</div>
```
