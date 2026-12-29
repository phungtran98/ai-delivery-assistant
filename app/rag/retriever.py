"""
Vector similarity search with project isolation
"""
import os
import psycopg
from openai import OpenAI
from app.telemetry import model_usage


def search_similar(
        query: str,
        project_id: str,
        top_k: int = 5,
        *, timeout: int = 12,
) -> list[dict]:
    """
    Search similar chunks with project filtering

    Args:
        query: Search query
        project_id: ALPHA, BETA, or GAMMA
        top_k: Number of results (default 5 for Recall@5)

    Returns:
        List of dicts with: doc_id, text, similarity, source_path, project_id

    Security: Filters project_id IN SQL WHERE clause (not after fetch)
    """
    # Setup
    db_url = os.environ["DATABASE_URL"]
    api_key = os.environ["OPENAI_API_KEY"]
    base_url = os.environ["OPENAI_BASE_URL"]
    model = os.environ["EMBEDDING_MODEL"]

    try:
        with OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=0) as client:
            response = client.embeddings.create(model=model, input=query)
        query_embedding = response.data[0].embedding
        model_usage(response, operation="retrieval_embedding", model=model, embedding=True)
    except Exception as e:
        raise RuntimeError("query_embedding_unavailable") from e

    # Search in database with project filter
    # CRITICAL: WHERE project_id = %s BEFORE vector search
    sql = """
        SELECT
            doc_id,
            text,
            source_path,
            project_id,
            chunk_index,
            1 - (embedding <=> %s::vector) as similarity
        FROM document_chunks
        WHERE project_id = %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s;
    """

    try:
        with psycopg.connect(db_url, connect_timeout=timeout) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT set_config('statement_timeout', %s, true)", (str(timeout * 1000),))
                cur.execute(sql, (
                    query_embedding,  # For similarity calculation
                    project_id,  # Filter: WHERE project_id = ...
                    query_embedding,  # For ORDER BY
                    top_k
                ))
                rows = cur.fetchall()
    except Exception as e:
        raise RuntimeError("retrieval_database_unavailable") from e

    # Format results
    results = []
    for row in rows:
        results.append({
            "doc_id": row[0],
            "text": row[1],
            "source_path": row[2],
            "project_id": row[3],
            "chunk_index": row[4],
            "similarity": float(row[5])
        })

    return results
