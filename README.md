# Interfaith Table Assigner

Simple Streamlit app to load a registrations CSV, expand attendees, and assign people to tables while attempting to maximize congregation diversity. Families may be kept together when the option is enabled.

Quick start (requires Python 3.8+):

1. Create a virtual environment and install deps:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Run the app:

```bash
streamlit run app.py
```

3. In the browser UI, upload your CSV, set table size, toggle "Keep families together", then click "Assign tables" and download the results.

Files created:
- `app.py` — Streamlit UI
- `parse.py` — CSV parser and attendee expansion
- `sorter.py` — table assignment algorithm
