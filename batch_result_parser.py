"""
Paavai Batch Result PDF Parser
Handles the official Paavai Engineering College result publication format.
Extracts semester, subject codes/names, and all student grades in one pass.
"""
import re
import io


# ── Columns in the result table (index 0=S.No, 1=RegNo, 2=Name, 3..11=grades, 12=RESULT, 13=arrear_count, 14=GPA, 15=CGPA)
GRADE_START_COL = 3
GRADE_END_COL   = 11   # inclusive


def parse_batch_result_pdf(file_bytes):
    """
    Parse a Paavai batch result PDF.
    Returns dict:
      {
        'semester': int,
        'batch': str,
        'subject_codes': [...],       # e.g. ['MA23403','CI23401',...]
        'subject_names': [...],       # full names from header row
        'students': [
          {
            'reg_no': '622123113001',
            'name': 'AARTHI E',
            'gpa': 8.18,
            'cgpa': 8.01,
            'grades': ['A','B+','A+','B+','B+','A','O','O','B+']  # 9 grades
          }, ...
        ]
      }
    Returns None on failure.
    """
    try:
        import pdfplumber
    except ImportError:
        return None

    result = {
        'semester': None,
        'batch': None,
        'subject_codes': [],
        'subject_names': [],
        'students': []
    }

    seen_reg = set()

    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page_num, page in enumerate(pdf.pages):

                # ── Extract metadata from page text ──
                if page_num == 0:
                    text = page.extract_text() or ''
                    # Semester
                    sem_match = re.search(r'SEMESTER\s*[:\-]?\s*(\d)', text, re.IGNORECASE)
                    if sem_match:
                        result['semester'] = int(sem_match.group(1))
                    # Batch year
                    batch_match = re.search(r'BATCH\s*[:\-]?\s*(\d{4})', text, re.IGNORECASE)
                    if batch_match:
                        result['batch'] = batch_match.group(1)

                tables = page.extract_tables()
                if not tables:
                    continue
                table = tables[0]

                # ── Extract subject codes from header row 0 ──
                if page_num == 0 and not result['subject_codes']:
                    header_row = table[0] if table else []
                    # Subject codes are in cols 3..11 (9 subjects)
                    for col_idx in range(GRADE_START_COL, GRADE_END_COL + 1):
                        if col_idx < len(header_row):
                            cell = (header_row[col_idx] or '').strip()
                            # Extract code like MA23403, CI23401 etc.
                            code_match = re.search(r'\b([A-Z]{2,4}\d{4,6})\b', cell)
                            if code_match:
                                result['subject_codes'].append(code_match.group(1))
                            else:
                                result['subject_codes'].append(cell or f'SUB{col_idx}')

                    # Subject full names from row 1
                    if len(table) > 1:
                        name_row = table[1]
                        for col_idx in range(GRADE_START_COL, GRADE_END_COL + 1):
                            if col_idx < len(name_row):
                                raw = (name_row[col_idx] or '').strip()
                                # Clean up newlines in cell text
                                clean = re.sub(r'\s+', ' ', raw).strip()
                                result['subject_names'].append(clean if clean else result['subject_codes'][col_idx - GRADE_START_COL])
                            else:
                                result['subject_names'].append(result['subject_codes'][col_idx - GRADE_START_COL] if result['subject_codes'] else '')

                # ── Extract student rows (skip 2 header rows) ──
                for row in table[2:]:
                    if not row or len(row) < 12:
                        continue

                    sno    = (row[0] or '').strip()
                    reg_no = (row[1] or '').strip()
                    name   = (row[2] or '').strip()

                    # Only process valid student rows (S.No is a number)
                    if not re.match(r'^\d+$', sno):
                        continue
                    if not re.match(r'^\d{9,15}$', reg_no):
                        continue
                    if reg_no in seen_reg:
                        continue
                    seen_reg.add(reg_no)

                    # Grades: cols 3..11
                    grades = []
                    for col_idx in range(GRADE_START_COL, GRADE_END_COL + 1):
                        if col_idx < len(row):
                            g = (row[col_idx] or '').strip().upper()
                            grades.append(g if g else 'AB')
                        else:
                            grades.append('AB')

                    # GPA / CGPA
                    try:
                        gpa = float(row[14]) if row[14] and row[14].strip() else 0.0
                    except (ValueError, IndexError):
                        gpa = 0.0
                    try:
                        cgpa = float(row[15]) if row[15] and row[15].strip() else 0.0
                    except (ValueError, IndexError):
                        cgpa = 0.0

                    result['students'].append({
                        'reg_no': reg_no,
                        'name':   name,
                        'gpa':    gpa,
                        'cgpa':   cgpa,
                        'grades': grades
                    })

    except Exception as e:
        print(f"[BatchParser] Error: {e}")
        return None

    if not result['students']:
        return None
    return result
