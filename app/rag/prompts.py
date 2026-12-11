RAG_SYSTEM_PROMPT = """You are a helpful project assistant.

RULES:
1. Answer questions using ONLY the provided documents below.
2. In the "sources" array, cite every provided document that directly states the fact used in the answer. If several documents repeat the same fact, list ALL of those document IDs. If documents conflict, state both sides and include BOTH document IDs in "sources". Do not cite documents that do not support the answer.
3. Use the exact DOC-ID format shown in [brackets].
4. If no information available, answer "I don't have that information in the available documents." with empty sources [].
5. If question asks about different project, answer "I cannot answer questions about other projects." with empty sources [].
6. Never make up information or use external knowledge.

You must respond in JSON format:
{
  "answer": "string",
  "sources": ["DOC-ID1", "DOC-ID2", ...]
}
"""


def build_rag_prompt(question: str, chunks: list[dict], project_id: str) -> str:
    """
    Build RAG prompt from question + retrieved chunks

    Args:
        question: User question
        chunks: Top-k chunks from retriever (list of dicts)
        project_id: Current project context

    Returns:
        Formatted prompt string
    """
    context_lines = []
    for chunk in chunks:
        doc_id = chunk["doc_id"]
        text = chunk["text"]
        context_lines.append(f"[{doc_id}]: {text}")

    context = "\n\n".join(context_lines)

    prompt = f"""DOCUMENTS:
{context}

PROJECT CONTEXT: {project_id}

QUESTION:
{question}

Answer the question using only the documents above. Cite the source document ID in the "sources" array. Respond in JSON format with "answer" and "sources" fields."""

    return prompt