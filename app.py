import streamlit as st
import pandas as pd
import tempfile
import os
from parse import load_registrations, expand_attendees
from sorter import assign_tables
import copy


st.set_page_config(page_title='Interfaith Table Assigner', layout='wide')

st.title('Interfaith Table Assigner')

uploaded = st.file_uploader('Upload registrations CSV', type=['csv'])
table_size = st.number_input('People per table', min_value=2, value=10)
keep_families = st.checkbox('Keep families together', value=True)

if uploaded is not None:
    # write uploaded file to a temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as tmp:
        tmp.write(uploaded.getvalue())
        tmp_path = tmp.name

    try:
        rows = load_registrations(tmp_path)
        # expand_attendees enforces declared totals by default
        attendees = expand_attendees(rows)
    except Exception as e:
        st.error(f'Error parsing CSV: {e}')
        attendees = []

    # compute declared total for display
    declared_total = 0
    for r in rows:
        c = r.get('How many people will attend the event?', '').strip()
        try:
            declared_total += int(c)
        except Exception:
            pass

    st.markdown(f'**Parsed registrations:** {len(rows)} rows → **{len(attendees)} attendees**')
    st.markdown(f'**Declared total from CSV:** {declared_total}')

    if st.button('Assign tables'):
        tables, flat = assign_tables(attendees, table_size=table_size, keep_families=keep_families)

        # store in session state for manual editing
        st.session_state['tables'] = tables
        st.session_state['flat'] = flat
        st.session_state['keep_families'] = keep_families
        st.session_state['table_size'] = table_size

        # Flag families larger than table
        large_fams = []
        seen_fams = set()
        for a in flat:
            fam = a['family_id']
            if fam in seen_fams:
                continue
            seen_fams.add(fam)
            fam_size = sum(1 for x in flat if x['family_id'] == fam)
            if fam_size > table_size:
                large_fams.append((fam, fam_size))

        if large_fams:
            st.warning('Families larger than table size detected:')
            for fam, sz in large_fams:
                st.write(f'- {fam}: {sz} people')

        # allow manual edits if tables are in session state
        if 'tables' in st.session_state:
            tables_state = st.session_state['tables']
        else:
            tables_state = tables

        # rebuild flat from current state
        flat = []
        for ti, table in enumerate(tables_state, start=1):
            for person in table:
                rec = dict(person)
                rec['table'] = ti
                flat.append(rec)

        df = pd.DataFrame(flat)
        st.subheader('Seating assignments')
        # include Family Name (from Last Name) when available
        display_cols = ['table', 'attendee_name', 'family_name', 'family_id', 'congregation', 'email']
        for c in display_cols:
            if c not in df.columns:
                df[c] = ''
        df_display = df[display_cols].sort_values(['table']).reset_index(drop=True)
        # highlight placeholder attendee names (e.g. 'Attendee 2') in the seating table
        placeholders = df_display['attendee_name'].fillna('').str.startswith('Attendee ')

        def highlight_placeholder(col):
            if col.name == 'attendee_name':
                return ['background-color: yellow' if placeholders.iloc[i] else '' for i in range(len(col))]
            return ['' for _ in range(len(col))]

        styled_display = df_display.style.apply(highlight_placeholder, axis=0)
        st.dataframe(styled_display)

        # diversity metrics
        unique_counts = df.groupby('table')['congregation'].nunique()
        st.markdown(f"**Unique congregations per table (min/mean/max):** {int(unique_counts.min())} / {unique_counts.mean():.2f} / {int(unique_counts.max())}")

        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button('Download assignments CSV', data=csv, file_name='assignments.csv', mime='text/csv')
        # Summary report: totals by congregation and per-table breakdown
        st.markdown('---')
        st.subheader('Summary report')

        # Total per congregation
        cong_totals = df.groupby('congregation').size().reset_index(name='count').sort_values('count', ascending=False)
        st.markdown('**Total attendees by congregation**')
        st.table(cong_totals)

        # Per-table breakdown
        st.markdown('**Per-table breakdown (congregations as rows; tables as columns)**')
        table_cong = df.groupby(['table', 'congregation']).size().reset_index(name='count')
        # pivot for display (transpose so congregations are rows)
        pivot = table_cong.pivot(index='table', columns='congregation', values='count').fillna(0).astype(int)
        pivot_t = pivot.T

        # build mask for placeholder attendees (attendee_name starting with 'Attendee ')
        df['is_placeholder'] = df['attendee_name'].str.startswith('Attendee ')
        placeholder_grp = df[df['is_placeholder']].groupby(['table', 'congregation']).size().reset_index(name='count')
        if not placeholder_grp.empty:
            mask = placeholder_grp.pivot(index='congregation', columns='table', values='count').fillna(0).astype(int)
            # align mask to pivot_t index/columns
            mask = mask.reindex(index=pivot_t.index, columns=pivot_t.columns, fill_value=0)
        else:
            mask = pivot_t.copy()
            mask.loc[:, :] = 0

        # style pivot_t: highlight cells where mask > 0
        def style_row(row):
            cong = row.name
            styles = []
            for col in pivot_t.columns:
                try:
                    val = mask.loc[cong, col]
                except Exception:
                    val = 0
                styles.append('background-color: yellow' if val and val > 0 else '')
            return styles

        styled = pivot_t.style.apply(style_row, axis=1)
        st.dataframe(styled)

        # Small diversity summary
        unique_counts = df.groupby('table')['congregation'].nunique()
        st.markdown(f"**Unique congregations per table (min/mean/max):** {int(unique_counts.min())} / {unique_counts.mean():.2f} / {int(unique_counts.max())}")


    # cleanup temp file
    try:
        os.unlink(tmp_path)
    except Exception:
        pass
