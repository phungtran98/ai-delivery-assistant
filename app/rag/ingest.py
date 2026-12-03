"""
Document ingestion pipeline
Run: python app/rag/ingest.py
"""
import json
import os
import sys
from pathlib import Path
import psycopg
from openai import OpenAI
from dotenv import load_dotenv

# Setup paths
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.rag.chunker import chunk_document

# Config
MANIFEST = ROOT / "data/documents/manifest.json"
DOCS_DIR = ROOT / "data/documents"


def load_manifest():
    """Load document manifest"""
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def read_document(path: str) -> str:
    """Read document content"""
    full_path = ROOT / path
    return full_path.read_text(encoding="utf-8")


def get_embedding(text: str, client: OpenAI, model: str) -> list[float]:
    """Get embedding from OpenAI API"""
    try:
        response = client.embeddings.create(
            model=model,
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"❌ Embedding API error: {e}")
        raise


def ingest_documents(clear_existing: bool = False):
    """
    Ingest all documents from manifest into pgvector

    Steps:
    1. Load manifest (15 docs)
    2. Optionally clear existing data
    3. For each doc:
       - Read file
       - Chunk text
       - Get embeddings
       - Insert to DB
    4. Verify: 15 distinct doc_ids
    """
    # Setup
    db_url = os.environ["DATABASE_URL"]
    api_key = os.environ["OPENAI_API_KEY"]
    base_url = os.environ["OPENAI_BASE_URL"]
    model = os.environ["EMBEDDING_MODEL"]

    client = OpenAI(api_key=api_key, base_url=base_url)

    print("📂 Loading manifest...")
    docs = load_manifest()
    print(f"   Found {len(docs)} documents")

    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            # Clear existing data if requested
            if clear_existing:
                print("🗑️  Clearing existing chunks...")
                cur.execute("DELETE FROM document_chunks")
                conn.commit()
                print("   Cleared")

            # Process each document
            total_chunks = 0

            for doc in docs:
                doc_id = doc["doc_id"]
                project_id = doc["project_id"]
                path = doc["path"]

                print(f"\n📄 Processing {doc_id} ({project_id})...")

                # Read document
                try:
                    content = read_document(path)
                    print(f"   Read {len(content)} chars")
                except Exception as e:
                    print(f"   ❌ Failed to read: {e}")
                    continue

                # Chunk document
                chunks = chunk_document(content, doc_id, max_tokens=600)
                print(f"   Chunked into {len(chunks)} chunk(s)")

                # Process each chunk
                for chunk_data in chunks:
                    chunk_text = chunk_data["text"]
                    chunk_index = chunk_data["chunk_index"]

                    # Get embedding
                    try:
                        embedding = get_embedding(chunk_text, client, model)
                        print(f"   ✅ Chunk {chunk_index}: embedded ({len(embedding)} dims)")
                    except Exception as e:
                        print(f"   ❌ Chunk {chunk_index}: embedding failed")
                        continue

                    # Insert to DB
                    try:
                        cur.execute("""
                                    INSERT INTO document_chunks
                                        (doc_id, project_id, chunk_index, text, embedding, source_path)
                                    VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (doc_id, chunk_index) DO NOTHING
                                    """, (
                                        doc_id,
                                        project_id,
                                        chunk_index,
                                        chunk_text,
                                        embedding,
                                        path
                                    ))
                        conn.commit()
                        total_chunks += 1
                    except Exception as e:
                        print(f"   ❌ Insert failed: {e}")
                        conn.rollback()

            # Verify
            print("\n📊 Verification:")
            cur.execute("SELECT COUNT(DISTINCT doc_id) FROM document_chunks")
            doc_count = cur.fetchone()[0]
            print(f"   Documents indexed: {doc_count}/15")

            cur.execute("SELECT COUNT(*) FROM document_chunks")
            chunk_count = cur.fetchone()[0]
            print(f"   Total chunks: {chunk_count}")

            cur.execute("""
                        SELECT project_id, COUNT(DISTINCT doc_id) as docs, COUNT(*) as chunks
                        FROM document_chunks
                        GROUP BY project_id
                        ORDER BY project_id
                        """)
            for row in cur.fetchall():
                print(f"   {row[0]}: {row[1]} docs, {row[2]} chunks")

            if doc_count == 15:
                print("\n🎉 Ingestion completed successfully!")
            else:
                print(f"\n⚠️  Expected 15 docs, got {doc_count}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--clear", action="store_true", help="Clear existing data")
    args = parser.parse_args()

    ingest_documents(clear_existing=args.clear)