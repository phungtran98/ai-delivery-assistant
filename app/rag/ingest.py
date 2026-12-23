"""Synchronize project documents with pgvector.

Run python app/rag/ingest.py to sync the manifest or pass --doc-id to sync one file.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import NamedTemporaryFile

from dotenv import load_dotenv
from openai import OpenAI
import psycopg

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.rag.chunker import chunk_document

DOCS_DIR = ROOT / "data" / "documents"
MANIFEST = DOCS_DIR / "manifest.json"


@dataclass(frozen=True)
class IngestResult:
    doc_id: str
    added: int
    updated: int
    removed: int
    unchanged: int
    embeddings_created: int
    tokens_used: int


class DocumentChangedError(Exception):
    """The source file changed while the editor was open."""


def load_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _document_path(path: str) -> Path:
    source = (ROOT / path).resolve()
    if not source.is_relative_to(DOCS_DIR.resolve()) or source.suffix not in {".md", ".txt"}:
        raise ValueError("Only Markdown and text files in the document corpus can be indexed.")
    return source


def read_document(path: str) -> str:
    return _document_path(path).read_text(encoding="utf-8")


def get_embedding(text: str, client: OpenAI, model: str) -> tuple[list[float], int]:
    response = client.embeddings.create(model=model, input=text)
    return response.data[0].embedding, response.usage.total_tokens


def list_indexed_chunks(doc_id: str, project_id: str) -> list[tuple[int, str]]:
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as conn:
        return conn.execute(
            """
            SELECT chunk_index, text FROM document_chunks
            WHERE doc_id = %s AND project_id = %s
            ORDER BY chunk_index
            """,
            (doc_id, project_id),
        ).fetchall()


def _write_document(path: str, text: str) -> None:
    source = _document_path(path)
    mode = stat.S_IMODE(source.stat().st_mode)
    pending = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=source.parent, delete=False) as file:
            pending = Path(file.name)
            file.write(text)
        pending.chmod(mode)
        pending.replace(source)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def _sync_chunks(cur, doc: dict, content: str) -> IngestResult:
    doc_id, project_id, path = doc["doc_id"], doc["project_id"], doc["path"]
    rows = cur.execute(
        """
        SELECT chunk_index, text, embedding::text, project_id, source_path
        FROM document_chunks WHERE doc_id = %s
        """,
        (doc_id,),
    ).fetchall()
    indexed = {index: (text, project, source) for index, text, _, project, source in rows}
    vectors = {text: vector for _, text, vector, _, _ in rows}
    chunks = chunk_document(content, doc_id) if content.strip() else []

    added = updated = unchanged = embedded = tokens = 0
    client = None
    for chunk in chunks:
        index, text = chunk["chunk_index"], chunk["text"]
        previous = indexed.get(index)
        if previous == (text, project_id, path):
            unchanged += 1
            continue

        if text not in vectors:
            if client is None:
                model = os.environ["EMBEDDING_MODEL"]
                client = OpenAI(
                    api_key=os.environ["OPENAI_API_KEY"],
                    base_url=os.environ["OPENAI_BASE_URL"],
                    timeout=30.0,
                    max_retries=1,
                )
            vector, used = get_embedding(text, client, model)
            vectors[text] = json.dumps(vector)
            embedded += 1
            tokens += used

        cur.execute(
            """
            INSERT INTO document_chunks (doc_id, project_id, chunk_index, text, embedding, source_path)
            VALUES (%s, %s, %s, %s, %s::vector, %s)
            ON CONFLICT (doc_id, chunk_index) DO UPDATE
            SET project_id = EXCLUDED.project_id, text = EXCLUDED.text,
                embedding = EXCLUDED.embedding, source_path = EXCLUDED.source_path
            """,
            (doc_id, project_id, index, text, vectors[text], path),
        )
        added += previous is None
        updated += previous is not None

    removed = cur.execute(
        "DELETE FROM document_chunks WHERE doc_id = %s AND chunk_index >= %s",
        (doc_id, len(chunks)),
    ).rowcount
    return IngestResult(doc_id, added, updated, removed, unchanged, embedded, tokens)


def ingest_documents(
    clear_existing: bool = False,
    *,
    doc_id: str | None = None,
    edited_text: str | None = None,
    expected_text: str | None = None,
) -> list[IngestResult]:
    """Incrementally sync one document or the full manifest.

    The editor can supply edited_text and its original snapshot. The source is
    replaced only after every required embedding has been generated.
    """
    if clear_existing and doc_id is not None:
        raise ValueError("A full rebuild cannot be limited to one document.")
    if edited_text is not None and (doc_id is None or expected_text is None):
        raise ValueError("An edit requires a document ID and the original source text.")

    docs = [doc for doc in load_manifest() if doc_id is None or doc["doc_id"] == doc_id]
    if doc_id is not None and not docs:
        raise ValueError(f"Unknown document ID: {doc_id}")
    if not docs:
        raise ValueError("The document manifest is empty.")

    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as conn:
        with conn.cursor() as cur:
            # Serialize ingestion runs so a second sync compares against the latest committed chunks.
            cur.execute("SELECT pg_advisory_xact_lock(hashtext('delivery-assistant:document_chunks'))")
            if clear_existing:
                cur.execute("DELETE FROM document_chunks")

            results = []
            for doc in docs:
                source = read_document(doc["path"])
                if edited_text is not None and source not in (expected_text, edited_text):
                    raise DocumentChangedError(doc["doc_id"])

                content = source if edited_text is None else edited_text
                results.append(_sync_chunks(cur, doc, content))
                if read_document(doc["path"]) != source:
                    raise DocumentChangedError(doc["doc_id"])
                if source != content:
                    _write_document(doc["path"], content)
            return results


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--doc-id", help="Sync just this document from the manifest.")
    options.add_argument("--clear", action="store_true", help="Rebuild all embeddings and replace the index.")
    args = parser.parse_args()

    for result in ingest_documents(clear_existing=args.clear, doc_id=args.doc_id):
        print(
            f"{result.doc_id}: {result.added} added, {result.updated} updated, "
            f"{result.removed} removed, {result.unchanged} unchanged, "
            f"{result.embeddings_created} new embeddings ({result.tokens_used} tokens)"
        )
