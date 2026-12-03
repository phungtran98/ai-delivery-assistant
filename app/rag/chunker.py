"""
Text chunking utilities
"""
import tiktoken


def count_tokens(text: str, encoding_name: str = "cl100k_base") -> int:
    """
    Count tokens in text

    Args:
        text: Text to count tokens for
        encoding_name: tiktoken encoding name (default: cl100k_base, used by OpenAI embeddings)

    Returns:
        Number of tokens
    """
    encoding = tiktoken.get_encoding(encoding_name)
    return len(encoding.encode(text))


def chunk_text(
        text: str,
        max_tokens: int = 600,
        overlap_tokens: int = 100,
        encoding_name: str = "cl100k_base"
) -> list[str]:
    """
    Chunk text into smaller pieces with overlap

    Args:
        text: Text to chunk
        max_tokens: Maximum tokens per chunk
        overlap_tokens: Overlap between chunks
        encoding_name: tiktoken encoding name (cl100k_base for OpenAI embeddings)

    Returns:
        List of text chunks

    Trade-offs:
    - 600 tokens: balance context vs granularity
    - 100 overlap: preserve context between chunks
    - For W3 docs (~400 tokens): usually 1 chunk per doc
    - cl100k_base: same encoding as GPT-4 and text-embedding-3-*
    """
    encoding = tiktoken.get_encoding(encoding_name)
    tokens = encoding.encode(text)

    # If text is short, return as single chunk
    if len(tokens) <= max_tokens:
        return [text]

    chunks = []
    start = 0

    while start < len(tokens):
        # Get chunk tokens
        end = start + max_tokens
        chunk_tokens = tokens[start:end]

        # Decode back to text
        chunk_str = encoding.decode(chunk_tokens)
        chunks.append(chunk_str)

        # Move to next chunk with overlap
        start = end - overlap_tokens

        # Prevent infinite loop
        if start >= len(tokens):
            break

    return chunks


def chunk_document(
        doc_text: str,
        doc_id: str,  # noqa: ARG001 - kept for API consistency
        max_tokens: int = 600
) -> list[dict]:
    """
    Chunk a document and prepare for insertion

    Args:
        doc_text: Document text to chunk
        doc_id: Document ID (for reference, not used in chunking)
        max_tokens: Maximum tokens per chunk

    Returns:
        List of dicts with: text, chunk_index, token_count
    """
    chunks = chunk_text(doc_text, max_tokens=max_tokens)

    return [
        {
            "text": chunk,
            "chunk_index": i,
            "token_count": count_tokens(chunk)
        }
        for i, chunk in enumerate(chunks)
    ]