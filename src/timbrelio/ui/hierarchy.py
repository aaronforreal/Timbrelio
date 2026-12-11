"""Browse saved nested feature partitions without fitting during interaction."""
import streamlit as st


def navigate(frame, context):
    columns = sorted(c for c in frame if c.startswith('hierarchy_') and c[10:].isdigit())
    if not columns:
        return frame, 'All'
    available = frame[columns].dropna(how='all')
    if available.empty:
        return frame, 'All'
    st.sidebar.markdown('### Explore within groups')
    st.sidebar.caption('Groups were computed from audio features. Zooming preserves saved map positions.')
    parent = 'All'
    selected = frame
    for level, col in enumerate(columns):
        options = sorted(str(v) for v in selected[col].dropna().unique() if str(v) != parent)
        if not options:
            break
        choice = st.sidebar.selectbox(f'Group level {level + 1}', ['All in this group'] + options,
                                     key=f'hierarchy:{context}:{parent}:{level}')
        if choice == 'All in this group':
            break
        selected = selected.loc[selected[col].eq(choice)]
        parent = choice
    st.caption(f'Hierarchy: {parent} · {len(selected):,} tracks. Select “All in this group” to move up.')
    return selected, parent
