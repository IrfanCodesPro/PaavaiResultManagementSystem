from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, jsonify
import sqlite3
import os
import io
from functools import wraps
from utils.ocr_parser import extract_from_image, extract_from_pdf, parse_subject_rows
from utils.bulk_parser import parse_bulk_students
from utils.pdf_gen import generate_transcript
from utils.batch_result_parser import parse_batch_result_pdf

app = Flask(__name__)
app.secret_key = 'paavai_secret_key_uats_2024'
app.jinja_env.globals.update(zip=zip)

DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')

# ─── DB ───────────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS batches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        batch_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        reg_no TEXT NOT NULL UNIQUE,
        gpa REAL DEFAULT 0.0,
        cgpa REAL DEFAULT 0.0,
        FOREIGN KEY (batch_id) REFERENCES batches(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        semester INTEGER NOT NULL,
        course_code TEXT NOT NULL,
        course_name TEXT NOT NULL,
        grade TEXT NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(id)
    )''')
    conn.commit()
    conn.close()

# ─── AUTH ─────────────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/', methods=['GET', 'POST'])
def login():
    if 'admin' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        if request.form['username'] == 'IOT' and request.form['password'] == 'ADMIN':
            session['admin'] = True
            return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    batches = conn.execute('SELECT * FROM batches ORDER BY id DESC').fetchall()
    total_students = conn.execute('SELECT COUNT(*) FROM students').fetchone()[0]
    total_batches  = len(batches)
    total_results  = conn.execute('SELECT COUNT(*) FROM results').fetchone()[0]
    arrears        = conn.execute("SELECT COUNT(*) FROM results WHERE grade IN ('RE','U')").fetchone()[0]
    conn.close()
    return render_template('dashboard.html', batches=batches,
                           total_students=total_students,
                           total_batches=total_batches,
                           total_results=total_results,
                           arrears=arrears)

# ─── BATCHES ──────────────────────────────────────────────────────────────────

@app.route('/batches')
@login_required
def batches():
    conn = get_db()
    rows = conn.execute('''SELECT b.*, COUNT(s.id) as student_count
                           FROM batches b LEFT JOIN students s ON b.id=s.batch_id
                           GROUP BY b.id ORDER BY b.id DESC''').fetchall()
    conn.close()
    return render_template('batches.html', batches=rows)

@app.route('/batches/create', methods=['POST'])
@login_required
def create_batch():
    name = request.form['name'].strip()
    if not name:
        flash('Batch name is required', 'danger')
        return redirect(url_for('batches'))
    try:
        conn = get_db()
        conn.execute('INSERT INTO batches (name) VALUES (?)', (name,))
        conn.commit()
        conn.close()
        flash(f'Batch "{name}" created successfully', 'success')
    except sqlite3.IntegrityError:
        flash(f'Batch "{name}" already exists', 'danger')
    return redirect(url_for('batches'))

@app.route('/batches/<int:batch_id>/delete', methods=['POST'])
@login_required
def delete_batch(batch_id):
    conn = get_db()
    students = conn.execute('SELECT id FROM students WHERE batch_id=?', (batch_id,)).fetchall()
    for s in students:
        conn.execute('DELETE FROM results WHERE student_id=?', (s['id'],))
    conn.execute('DELETE FROM students WHERE batch_id=?', (batch_id,))
    conn.execute('DELETE FROM batches WHERE id=?', (batch_id,))
    conn.commit()
    conn.close()
    flash('Batch deleted', 'success')
    return redirect(url_for('batches'))

# ─── STUDENTS ─────────────────────────────────────────────────────────────────

@app.route('/batches/<int:batch_id>/students')
@login_required
def students(batch_id):
    conn = get_db()
    batch = conn.execute('SELECT * FROM batches WHERE id=?', (batch_id,)).fetchone()
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('batches'))
    student_rows = conn.execute('SELECT * FROM students WHERE batch_id=? ORDER BY reg_no', (batch_id,)).fetchall()
    student_list = []
    for s in student_rows:
        arrears = conn.execute("SELECT COUNT(*) FROM results WHERE student_id=? AND grade IN ('RE','U')", (s['id'],)).fetchone()[0]
        student_list.append({'data': s, 'arrears': arrears})
    conn.close()

    # Compute stat groups
    total = len(student_list)
    clear = [e for e in student_list if e['arrears'] == 0]
    arrear_groups = {}
    for e in student_list:
        a = e['arrears']
        if a > 0:
            arrear_groups.setdefault(a, []).append(e)

    # Top 3 CGPA (ordered list for rank detection in template)
    sorted_by_cgpa = sorted(
        [e for e in student_list if e['data']['cgpa'] and float(e['data']['cgpa']) > 0],
        key=lambda e: float(e['data']['cgpa']), reverse=True
    )
    top3_list = [e['data']['id'] for e in sorted_by_cgpa[:3]]  # ordered: [rank1_id, rank2_id, rank3_id]
    top3_ids  = set(top3_list)

    # Arrear filter from query param
    arrear_filter = request.args.get('arrear_filter', 'all')

    if arrear_filter == 'clear':
        filtered = clear
    elif arrear_filter.isdigit():
        n = int(arrear_filter)
        filtered = [e for e in student_list if e['arrears'] == n]
    else:
        filtered = student_list

    # Build arrear count map {count: number_of_students}
    from collections import Counter
    arrear_counter = Counter(e['arrears'] for e in student_list)

    return render_template('students.html',
                           batch=batch,
                           students=filtered,
                           all_students=student_list,
                           top3_ids=top3_ids,
                           top3_list=top3_list,
                           arrear_filter=arrear_filter,
                           total=total,
                           clear_count=len(clear),
                           arrear_counter=dict(arrear_counter))

@app.route('/batches/<int:batch_id>/students/add', methods=['POST'])
@login_required
def add_student(batch_id):
    name   = request.form['name'].strip()
    reg_no = request.form['reg_no'].strip().upper()
    gpa    = request.form.get('gpa', 0) or 0
    cgpa   = request.form.get('cgpa', 0) or 0
    if not name or not reg_no:
        flash('Name and Register No are required', 'danger')
        return redirect(url_for('students', batch_id=batch_id))
    try:
        conn = get_db()
        conn.execute('INSERT INTO students (batch_id, name, reg_no, gpa, cgpa) VALUES (?,?,?,?,?)',
                     (batch_id, name, reg_no, gpa, cgpa))
        conn.commit()
        conn.close()
        flash(f'Student {name} added', 'success')
    except sqlite3.IntegrityError:
        flash(f'Register No {reg_no} already exists', 'danger')
    return redirect(url_for('students', batch_id=batch_id))

@app.route('/students/<int:student_id>/delete', methods=['POST'])
@login_required
def delete_student(student_id):
    conn = get_db()
    s = conn.execute('SELECT batch_id FROM students WHERE id=?', (student_id,)).fetchone()
    batch_id = s['batch_id'] if s else None
    conn.execute('DELETE FROM results WHERE student_id=?', (student_id,))
    conn.execute('DELETE FROM students WHERE id=?', (student_id,))
    conn.commit()
    conn.close()
    flash('Student deleted', 'success')
    return redirect(url_for('students', batch_id=batch_id))

@app.route('/students/<int:student_id>')
@login_required
def student_profile(student_id):
    conn = get_db()
    student = conn.execute('''SELECT s.*, b.name as batch_name FROM students s
                              JOIN batches b ON s.batch_id=b.id WHERE s.id=?''', (student_id,)).fetchone()
    if not student:
        flash('Student not found', 'danger')
        return redirect(url_for('dashboard'))
    semester = request.args.get('semester', 'all')
    if semester == 'all':
        results = conn.execute('SELECT * FROM results WHERE student_id=? ORDER BY semester, course_code',
                               (student_id,)).fetchall()
    else:
        results = conn.execute('SELECT * FROM results WHERE student_id=? AND semester=? ORDER BY course_code',
                               (student_id, int(semester))).fetchall()
    arrears = conn.execute("SELECT COUNT(*) FROM results WHERE student_id=? AND grade IN ('RE','U')",
                           (student_id,)).fetchone()[0]
    semesters_available = conn.execute('SELECT DISTINCT semester FROM results WHERE student_id=? ORDER BY semester',
                                       (student_id,)).fetchall()
    conn.close()
    return render_template('student_profile.html', student=student, results=results,
                           arrears=arrears, semesters=semesters_available,
                           selected_semester=semester)

@app.route('/students/<int:student_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_student(student_id):
    conn = get_db()
    student = conn.execute('SELECT * FROM students WHERE id=?', (student_id,)).fetchone()
    if request.method == 'POST':
        name   = request.form['name'].strip()
        reg_no = request.form['reg_no'].strip().upper()
        gpa    = request.form.get('gpa', 0) or 0
        cgpa   = request.form.get('cgpa', 0) or 0
        try:
            conn.execute('UPDATE students SET name=?, reg_no=?, gpa=?, cgpa=? WHERE id=?',
                         (name, reg_no, gpa, cgpa, student_id))
            conn.commit()
            conn.close()
            flash('Student updated', 'success')
            return redirect(url_for('student_profile', student_id=student_id))
        except sqlite3.IntegrityError:
            flash('Register number already exists', 'danger')
    conn.close()
    return render_template('edit_student.html', student=student)

# ─── RESULTS ──────────────────────────────────────────────────────────────────

@app.route('/students/<int:student_id>/results/add', methods=['POST'])
@login_required
def add_result(student_id):
    semester    = int(request.form['semester'])
    course_code = request.form['course_code'].strip().upper()
    course_name = request.form['course_name'].strip()
    grade       = request.form['grade'].strip().upper()

    VALID_GRADES = {'O', 'A+', 'A', 'B+', 'B', 'C', 'RE', 'U'}
    if grade not in VALID_GRADES:
        flash(f'Invalid grade "{grade}". Allowed: O, A+, A, B+, B, C, RE, U', 'danger')
        return redirect(url_for('student_profile', student_id=student_id, semester=semester))

    conn = get_db()
    conn.execute('INSERT INTO results (student_id, semester, course_code, course_name, grade) VALUES (?,?,?,?,?)',
                 (student_id, semester, course_code, course_name, grade))
    conn.commit()
    conn.close()
    flash('Subject added', 'success')
    return redirect(url_for('student_profile', student_id=student_id, semester=semester))

@app.route('/results/<int:result_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_result(result_id):
    conn = get_db()
    result = conn.execute('SELECT * FROM results WHERE id=?', (result_id,)).fetchone()
    if request.method == 'POST':
        course_code = request.form['course_code'].strip().upper()
        course_name = request.form['course_name'].strip()
        grade       = request.form['grade'].strip().upper()
        semester    = int(request.form['semester'])
        conn.execute('UPDATE results SET course_code=?, course_name=?, grade=?, semester=? WHERE id=?',
                     (course_code, course_name, grade, semester, result_id))
        conn.commit()
        student_id = result['student_id']
        conn.close()
        flash('Result updated', 'success')
        return redirect(url_for('student_profile', student_id=student_id))
    conn.close()
    return render_template('edit_result.html', result=result)

@app.route('/results/<int:result_id>/delete', methods=['POST'])
@login_required
def delete_result(result_id):
    conn = get_db()
    r = conn.execute('SELECT student_id FROM results WHERE id=?', (result_id,)).fetchone()
    student_id = r['student_id'] if r else None
    conn.execute('DELETE FROM results WHERE id=?', (result_id,))
    conn.commit()
    conn.close()
    flash('Subject deleted', 'success')
    return redirect(url_for('student_profile', student_id=student_id))

# ─── BULK IMPORT ──────────────────────────────────────────────────────────────

@app.route('/batches/<int:batch_id>/bulk-import', methods=['GET', 'POST'])
@login_required
def bulk_import(batch_id):
    conn = get_db()
    batch = conn.execute('SELECT * FROM batches WHERE id=?', (batch_id,)).fetchone()
    conn.close()
    if not batch:
        flash('Batch not found', 'danger')
        return redirect(url_for('batches'))
    if request.method == 'POST':
        raw_text = request.form['raw_text']
        students_parsed = parse_bulk_students(raw_text)
        added, skipped = 0, 0
        conn = get_db()
        for s in students_parsed:
            try:
                conn.execute('INSERT INTO students (batch_id, name, reg_no, gpa, cgpa) VALUES (?,?,?,?,?)',
                             (batch_id, s['name'], s['reg_no'], 0, 0))
                added += 1
            except sqlite3.IntegrityError:
                skipped += 1
        conn.commit()
        conn.close()
        flash(f'{added} students added, {skipped} duplicates skipped', 'info')
        return redirect(url_for('students', batch_id=batch_id))
    return render_template('bulk_import.html', batch=batch)

# ─── DOCUMENT UPLOAD ──────────────────────────────────────────────────────────

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload_document():
    conn   = get_db()
    batches = conn.execute('SELECT * FROM batches').fetchall()
    conn.close()
    if request.method == 'POST':
        file = request.files.get('document')
        if not file or file.filename == '':
            flash('No file selected', 'danger')
            return redirect(url_for('upload_document'))
        filename   = file.filename.lower()
        file_bytes = file.read()
        if filename.endswith('.pdf'):
            text = extract_from_pdf(file_bytes)
        else:
            text = extract_from_image(file_bytes)
        subjects = parse_subject_rows(text)
        import re
        reg_match = re.search(r'\b\d{2}[A-Z]{2}\d{3}\b', text)
        if not reg_match:
            reg_match = re.search(r'\b\d{9,15}\b', text)
        reg_no    = reg_match.group(0) if reg_match else None
        sem_match = re.search(r'semester[\s\-:]*(\d)', text, re.IGNORECASE)
        semester  = int(sem_match.group(1)) if sem_match else None
        return render_template('upload_preview.html',
                               reg_no=reg_no, semester=semester,
                               subjects=subjects, raw_text=text,
                               batches=batches)
    return render_template('upload_document.html', batches=batches)

@app.route('/upload/confirm', methods=['POST'])
@login_required
def upload_confirm():
    reg_no   = request.form['reg_no'].strip().upper()
    semester = int(request.form['semester'])
    mode     = request.form.get('mode', 'skip')
    codes    = request.form.getlist('course_code')
    names    = request.form.getlist('course_name')
    grades   = request.form.getlist('grade')
    conn    = get_db()
    student = conn.execute('SELECT * FROM students WHERE reg_no=?', (reg_no,)).fetchone()
    if not student:
        conn.close()
        flash(f'Student {reg_no} not found in database', 'danger')
        return redirect(url_for('upload_document'))
    student_id = student['id']
    if mode == 'replace':
        conn.execute('DELETE FROM results WHERE student_id=? AND semester=?', (student_id, semester))
    added = 0
    for code, name, grade in zip(codes, names, grades):
        if mode == 'skip':
            exists = conn.execute('SELECT id FROM results WHERE student_id=? AND semester=? AND course_code=?',
                                  (student_id, semester, code)).fetchone()
            if exists:
                continue
        conn.execute('INSERT INTO results (student_id, semester, course_code, course_name, grade) VALUES (?,?,?,?,?)',
                     (student_id, semester, code, name, grade))
        added += 1
    conn.commit()
    conn.close()
    flash(f'{added} subjects imported for {reg_no} — Semester {semester}', 'success')
    return redirect(url_for('student_profile', student_id=student['id']))


# ─── BATCH RESULT IMPORT ──────────────────────────────────────────────────────────────────────

@app.route('/batch-result-import', methods=['GET', 'POST'])
@login_required
def batch_result_import():
    conn    = get_db()
    batches = conn.execute('SELECT * FROM batches ORDER BY id DESC').fetchall()
    conn.close()
    if request.method == 'POST':
        file        = request.files.get('result_pdf')
        batch_id    = request.form.get('batch_id', '').strip()
        batch_name  = request.form.get('batch_name', '').strip()
        mode        = request.form.get('mode', 'skip')

        if not file or file.filename == '':
            flash('No file selected', 'danger')
            return redirect(url_for('batch_result_import'))

        # Resolve batch — use existing or create new
        conn = get_db()
        if batch_id:
            batch_row = conn.execute('SELECT * FROM batches WHERE id=?', (batch_id,)).fetchone()
            resolved_batch_id = batch_row['id'] if batch_row else None
        elif batch_name:
            existing = conn.execute('SELECT * FROM batches WHERE name=?', (batch_name,)).fetchone()
            if existing:
                resolved_batch_id = existing['id']
            else:
                conn.execute('INSERT INTO batches (name) VALUES (?)', (batch_name,))
                conn.commit()
                resolved_batch_id = conn.execute('SELECT id FROM batches WHERE name=?', (batch_name,)).fetchone()['id']
                flash(f'New batch "{batch_name}" created automatically.', 'info')
        else:
            conn.close()
            flash('Please select an existing batch or type a new batch name.', 'danger')
            return redirect(url_for('batch_result_import'))

        if not resolved_batch_id:
            conn.close()
            flash('Batch not found.', 'danger')
            return redirect(url_for('batch_result_import'))

        batch_row = conn.execute('SELECT * FROM batches WHERE id=?', (resolved_batch_id,)).fetchone()
        conn.close()

        file_bytes = file.read()
        parsed = parse_batch_result_pdf(file_bytes)
        if not parsed:
            flash('Could not parse this PDF. Ensure it is a Paavai result publication PDF.', 'danger')
            return redirect(url_for('batch_result_import'))

        # Inject resolved batch into parsed
        parsed['resolved_batch_id']   = resolved_batch_id
        parsed['resolved_batch_name'] = batch_row['name']
        parsed['mode']                = mode

        # Store parsed data in session so confirm route can read it safely
        session['batch_import_parsed'] = {
            'students':      parsed['students'],
            'subject_codes': parsed['subject_codes'],
            'subject_names': parsed['subject_names'],
        }

        conn    = get_db()
        batches = conn.execute('SELECT * FROM batches ORDER BY id DESC').fetchall()
        conn.close()

        return render_template('batch_result_preview.html',
                               parsed=parsed, batches=batches,
                               preselected_batch_id=resolved_batch_id,
                               preselected_mode=mode)
    return render_template('batch_result_import.html', batches=batches)


@app.route('/batch-result-import/confirm', methods=['POST'])
@login_required
def batch_result_confirm():
    batch_id = int(request.form['batch_id'])
    semester = int(request.form['semester'])
    mode     = request.form.get('mode', 'skip')

    # Read parsed data from session (avoids JSON encoding issues via hidden fields)
    parsed = session.get('batch_import_parsed')
    if not parsed:
        flash('Session expired. Please re-upload the PDF.', 'danger')
        return redirect(url_for('batch_result_import'))

    students      = parsed['students']
    subject_codes = parsed['subject_codes']
    subject_names = parsed['subject_names']
    conn = get_db()
    batch_row = conn.execute('SELECT * FROM batches WHERE id=?', (batch_id,)).fetchone()
    matched = 0; unmatched = []; results_added = 0; gpa_updated = 0
    for s in students:
        reg_no  = s['reg_no']
        student = conn.execute('SELECT * FROM students WHERE reg_no=? AND batch_id=?', (reg_no, batch_id)).fetchone()
        if not student:
            # Try any batch
            student = conn.execute('SELECT * FROM students WHERE reg_no=?', (reg_no,)).fetchone()
        if not student:
            unmatched.append(reg_no)
            continue
        matched += 1
        student_id = student['id']
        if s.get('gpa', 0):
            conn.execute('UPDATE students SET gpa=?, cgpa=? WHERE id=?', (s['gpa'], s['cgpa'], student_id))
            gpa_updated += 1
        if mode == 'replace':
            conn.execute('DELETE FROM results WHERE student_id=? AND semester=?', (student_id, semester))
        for code, name, grade in zip(subject_codes, subject_names, s['grades']):
            if not grade or grade in ('', '-', 'AB'):
                continue
            if mode == 'skip':
                exists = conn.execute(
                    'SELECT id FROM results WHERE student_id=? AND semester=? AND course_code=?',
                    (student_id, semester, code)).fetchone()
                if exists:
                    continue
            conn.execute(
                'INSERT INTO results (student_id, semester, course_code, course_name, grade) VALUES (?,?,?,?,?)',
                (student_id, semester, code, name, grade))
            results_added += 1
    conn.commit(); conn.close()
    batch_label = batch_row['name'] if batch_row else f'Batch #{batch_id}'
    msg = f'Imported Semester {semester} into "{batch_label}": {matched} students matched, {results_added} result entries saved, {gpa_updated} GPA/CGPA updated.'
    if unmatched:
        msg += f' {len(unmatched)} not found in DB: {", ".join(unmatched[:6])}{"…" if len(unmatched) > 6 else ""}'
    flash(msg, 'success' if matched > 0 else 'danger')
    return redirect(url_for('students', batch_id=batch_id))


# ─── TRANSCRIPT ───────────────────────────────────────────────────────────────

@app.route('/students/<int:student_id>/transcript')
@login_required
def download_transcript(student_id):
    conn    = get_db()
    student = conn.execute('''SELECT s.*, b.name as batch_name FROM students s
                              JOIN batches b ON s.batch_id=b.id WHERE s.id=?''', (student_id,)).fetchone()
    results = conn.execute('SELECT * FROM results WHERE student_id=? ORDER BY semester, course_code',
                           (student_id,)).fetchall()
    conn.close()
    pdf_bytes = generate_transcript(student, results)
    return send_file(io.BytesIO(pdf_bytes),
                     mimetype='application/pdf',
                     as_attachment=True,
                     download_name=f'{student["reg_no"]}_transcript.pdf')

if __name__ == '__main__':
    init_db()
    app.run(debug=True)