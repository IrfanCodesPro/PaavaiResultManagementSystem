import re

# Standard: 23IT001 style
REG_ALPHA   = re.compile(r'\b(\d{2}[A-Z]{2}\d{3})\b')
# Long numeric: 622123113001 style
REG_NUMERIC = re.compile(r'\b(\d{9,15})\b')


def parse_bulk_students(raw_text):
    students = []
    lines = raw_text.strip().split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue

        reg_match = REG_ALPHA.search(line)
        pattern_used = REG_ALPHA
        if not reg_match:
            reg_match = REG_NUMERIC.search(line)
            pattern_used = REG_NUMERIC
        if not reg_match:
            continue

        reg_no    = reg_match.group(1)
        name_part = pattern_used.sub('', line, count=1)
        name_part = re.sub(r'[\-,|;:]+', ' ', name_part)
        name_part = re.sub(r'^\s*\d{1,3}[\s.)\-]+', '', name_part)
        name      = re.sub(r'[\s\t]+', ' ', name_part).strip()

        if name:
            students.append({'reg_no': reg_no, 'name': name})
    return students
