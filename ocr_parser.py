import re, io

def extract_from_image(file_bytes):
    try:
        from PIL import Image
        import pytesseract
        img  = Image.open(io.BytesIO(file_bytes))
        return pytesseract.image_to_string(img)
    except Exception as e:
        return f"OCR Error: {e}"

def extract_from_pdf(file_bytes):
    text = ""
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t: text += t + "\n"
        if text.strip(): return text
    except Exception:
        pass
    try:
        import fitz
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        for page in doc:
            text += page.get_text() + "\n"
        return text
    except Exception as e:
        return f"PDF Error: {e}"

GRADE_PATTERN       = re.compile(r'\b(O|A\+|A|B\+|B|C|D|F|RE|W|AB|S|U|Pass|Fail|PASS|FAIL)\b')
COURSE_CODE_PATTERN = re.compile(r'\b([A-Z]{2,4}\d{3,4})\b')

def parse_subject_rows(text):
    subjects = []
    for line in text.split('\n'):
        line = line.strip()
        if not line: continue
        code_match  = COURSE_CODE_PATTERN.search(line)
        grade_match = GRADE_PATTERN.search(line)
        if code_match and grade_match:
            code  = code_match.group(1)
            grade = grade_match.group(1).upper()
            start, end = code_match.end(), grade_match.start()
            if end > start:
                name = line[start:end].strip(' -–:|,')
            else:
                name = GRADE_PATTERN.sub('', line[code_match.end():]).strip(' -–:|,')
            if name:
                subjects.append({'course_code': code, 'course_name': name, 'grade': grade})
    return subjects
