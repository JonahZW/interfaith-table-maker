import csv
import re
from typing import List, Dict, Any


def load_registrations(path: str) -> List[Dict[str, Any]]:
    """Load CSV registrations using csv.DictReader and return list of rows."""
    rows = []
    with open(path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            # normalize keys by stripping whitespace
            clean_row = {k.strip(): (v or '').strip() for k, v in row.items()}
            clean_row['_source_row'] = i + 1
            rows.append(clean_row)
    return rows


def is_summary_row(row: Dict[str, Any]) -> bool:
    # detect rows that are totals or metadata
    any_vals = ' '.join([str(v).lower() for v in row.values() if v])
    keywords = ['total registered', 'total', 'registered']
    if any(k in any_vals for k in keywords):
        return True

    # also detect rows that look like a trailing summary: most fields empty and one numeric in the count column
    person = (row.get('Person') or '').strip()
    names = (row.get('Please list each person attending individually') or '').strip()
    count_field = (row.get('How many people will attend the event?') or '').strip()
    other_vals = sum(1 for v in [person, names, row.get('Email') or '', row.get('Congregation') or ''] if v)
    if not person and not names and count_field and count_field.isdigit() and other_vals <= 1:
        return True

    return False


def split_names(field: str) -> List[str]:
    if not field:
        return []
    s = field.strip()
    # normalize some separators
    s = s.replace(';', ',')
    s = s.replace('\n', ',')
    s = s.replace('/', ',')

    # remove parenthetical notes embedded in names (e.g. "Jane (Nativity)")
    s = re.sub(r"\([^)]*\)", "", s)

    # split on commas, ' and ', ' & ' but avoid empty parts
    parts = re.split(r',\s*|\s+and\s+|\s+&\s+', s)
    parts = [p.strip() for p in parts if p and p.strip()]

    # drop common noise tokens
    cleaned = []
    for p in parts:
        # drop trailing notes like "." or stray labels
        p2 = re.sub(r"\s+\.$", "", p)
        if p2.lower() in ('and', '&'):
            continue
        cleaned.append(p2)

    return cleaned


def expand_attendees(rows: List[Dict[str, Any]], enforce_declared: bool = True) -> List[Dict[str, Any]]:
    """Expand registration rows into one attendee per dict.

    Each returned attendee has: source_row_id, family_id, attendee_name, email, congregation_label
    """
    attendees = []
    for row in rows:
        if is_summary_row(row):
            continue
        src = row.get('_source_row')
        count_field = row.get('How many people will attend the event?', '')
        try:
            declared_count = int(count_field) if count_field else None
        except ValueError:
            declared_count = None

        names_field = row.get('Please list each person attending individually', '')
        names = split_names(names_field) if names_field else []

        # fallback: if no names parsed but Last Name present and declared_count==1
        if not names and declared_count == 1:
            last = row.get('Last Name', '')
            if last:
                names = [last]

        if row.get('Congregation', '').lower() == 'other':
            congregation = row.get('Other affiliation', '').strip() or 'Other'
            other_flag = True
        else:
            congregation = row.get('Congregation', '').strip() or 'Unknown'
            other_flag = False

        family_name = row.get('Last Name', '').strip() or ''

        # treat the source row as a family unit
        family_id = f"fam_{src}"
        declared = declared_count if declared_count is not None else None

        # If declared is present and enforce_declared is True, trim or extend names to match
        if declared is not None and enforce_declared:
            if len(names) > declared:
                # too many parsed names — trim to declared
                names = names[:declared]
            elif len(names) < declared:
                # will append placeholders after adding parsed names
                pass

        # create attendees from parsed names
        for i, name in enumerate(names):
            attendees.append({
                'source_row': src,
                'family_id': family_id,
                'family_name': family_name,
                'attendee_name': name,
                'email': row.get('Email', '').strip(),
                'congregation': congregation,
                'other_flag': other_flag,
            })

        # If declared_count exists and names parsed fewer than declared_count,
        # create placeholder attendees to match the declared total.
        if declared is not None and declared > len(names):
            for i in range(len(names), declared):
                attendees.append({
                    'source_row': src,
                    'family_id': family_id,
                    'family_name': family_name,
                    'attendee_name': f'Attendee {i+1}',
                    'email': row.get('Email', '').strip(),
                    'congregation': congregation,
                    'other_flag': other_flag,
                })

        # If no declared count and no names, add a single placeholder
        if declared is None and not names:
            attendees.append({
                'source_row': src,
                'family_id': family_id,
                'family_name': family_name,
                'attendee_name': 'Attendee 1',
                'email': row.get('Email', '').strip(),
                'congregation': congregation,
                'other_flag': other_flag,
            })

    return attendees


if __name__ == '__main__':
    import sys
    path = sys.argv[1]
    rows = load_registrations(path)
    atts = expand_attendees(rows)
    print(f'Loaded {len(rows)} rows, expanded to {len(atts)} attendees')
