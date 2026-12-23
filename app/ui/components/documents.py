"""Corpus browser and editor for the local training documents."""
from __future__ import annotations

import streamlit as st

from app.rag import ingest


def render_documents() -> None:
    st.header("Project documents")
    try:
        manifest = ingest.load_manifest()
    except (OSError, ValueError):
        st.error("Could not load the document manifest.")
        return
    if not manifest:
        st.info("The document manifest is empty.")
        return

    filters = st.columns([1, 2])
    projects = sorted({doc["project_id"] for doc in manifest})
    project = filters[0].selectbox("Project", projects)
    docs = {doc["doc_id"]: doc for doc in manifest if doc["project_id"] == project}
    doc_id = filters[1].selectbox(
        "Document", list(docs), format_func=lambda key: f'{key} · {docs[key]["title"]}'
    )
    doc = docs[doc_id]
    st.caption(doc["path"])

    try:
        source = ingest.read_document(doc["path"])
    except (OSError, ValueError):
        st.error("Could not read the source file.")
        return

    editor_key = f"documents_body_{doc_id}"
    if st.session_state.get("documents_selected") != doc_id:
        st.session_state["documents_selected"] = doc_id
        st.session_state["documents_original"] = source
        st.session_state.pop("documents_result", None)

    original = st.session_state["documents_original"]
    if source != original:
        st.warning("The source file changed since you opened it.")
        if st.button("Reload source"):
            st.session_state["documents_original"] = source
            st.session_state.pop(editor_key, None)
            st.session_state.pop("documents_result", None)
            st.rerun()

    editor, index = st.columns([3, 2], gap="large")
    with editor:
        with st.form("document_editor"):
            text = st.text_area("Source text", value=original, height=520, key=editor_key)
            submitted = st.form_submit_button("Save and run ingestion", type="primary")

    if submitted:
        st.session_state.pop("documents_result", None)
        try:
            with st.spinner("Updating the document index…"):
                result, = ingest.ingest_documents(doc_id=doc_id, edited_text=text, expected_text=original)
        except ingest.DocumentChangedError:
            editor.error("The source has a newer edit. Reload it and apply your changes again.")
        except Exception:
            editor.error("Ingestion failed. Check the database and embedding configuration, then retry.")
        else:
            st.session_state["documents_original"] = text
            st.session_state["documents_result"] = result
            st.rerun()

    result = st.session_state.get("documents_result")
    if result is not None:
        editor.success(
            f"Index updated · {result.added} added · {result.updated} updated · "
            f"{result.removed} removed · {result.unchanged} unchanged · "
            f"{result.embeddings_created} new embeddings"
        )

    with index:
        st.subheader("Indexed chunks")
        try:
            chunks = ingest.list_indexed_chunks(doc_id, project)
        except Exception:
            st.warning("The index is unavailable. Check the database connection and schema.")
        else:
            if not chunks:
                st.info("This document has no indexed chunks.")
            for chunk_index, chunk_text in chunks:
                with st.expander(f"Chunk {chunk_index}", expanded=chunk_index == 0):
                    st.code(chunk_text, language=None)
