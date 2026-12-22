"""
Vector similarity search with project isolation
"""
import os
import psycopg
from openai import OpenAI


def search_similar(
        query: str,
        project_id: str,
        top_k: int = 5,
        *, timeout: int | None = None,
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

    api_options = {"timeout": timeout, "max_retries": 0} if timeout is not None else {}
    client = OpenAI(api_key=api_key, base_url=base_url, **api_options)

    # Get query embedding
    try:
        response = client.embeddings.create(
            model=model,
            input=query
        )
        query_embedding = response.data[0].embedding
        tokens_used = response.usage.total_tokens

        # Cost tracking
        COST_PER_1K_TOKENS = 0.00002  # text-embedding-3-small
        cost = (tokens_used / 1000) * COST_PER_1K_TOKENS

        # Optional: log to console (disable in production)
        import sys
        if os.environ.get("RAG_DEBUG") == "1":
            print(f"🔍 Query embedding: {tokens_used} tokens, ${cost:.6f}", file=sys.stderr)

    except Exception as e:
        raise RuntimeError(f"Failed to get query embedding: {e}")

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
        db_options = {}
        if timeout is not None:
            db_options = {"connect_timeout": timeout}
        with psycopg.connect(db_url, **db_options) as conn:
            with conn.cursor() as cur:
                if timeout is not None:
                    cur.execute("SELECT set_config('statement_timeout', %s, true)", (str(timeout * 1000),))
                cur.execute(sql, (
                    query_embedding,  # For similarity calculation
                    project_id,  # Filter: WHERE project_id = ...
                    query_embedding,  # For ORDER BY
                    top_k
                ))
                rows = cur.fetchall()
    except Exception as e:
        raise RuntimeError(f"Database query failed: {e}")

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
