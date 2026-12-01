
from sentence_transformers import SentenceTransformer
from sentence_transformers import util

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct
)


# Khoi tao Embedding Model
model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)


# Lab 7 - RAG

documents = [
    "Nhân viên được nghỉ phép 15 ngày mỗi năm.",
    "Giờ làm việc từ 8 giờ đến 17 giờ.",
    "Nhân viên cần đăng ký nghỉ phép trước 3 ngày."
]

doc_embeddings = model.encode(documents)

# Tao Vector Database rieng cho RAG
rag_db = QdrantClient(":memory:")

rag_db.create_collection(
    collection_name="company",
    vectors_config=VectorParams(
        size=384,
        distance=Distance.COSINE
    )
)

# Luu tai lieu
for i in range(len(documents)):
    rag_db.upsert(
        collection_name="company",
        points=[
            PointStruct(
                id=i,
                vector=doc_embeddings[i].tolist(),
                payload={"text": documents[i]}
            )
        ]
    )

# Cau hoi cua nguoi dung
question = "Mỗi năm tôi được nghỉ phép bao nhiêu ngày?"

question_embedding = model.encode(question)

# Tim Top 2 tai lieu
retrieved = rag_db.query_points(
    collection_name="company",
    query=question_embedding.tolist(),
    limit=2
).points

# Gom tai lieu thanh Context
context = "\n".join(
    result.payload["text"]
    for result in retrieved
)

print("\nRAG Context:")
print(context)

rag_db.close()




# Lab 7 - Generation
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
MODEL = os.getenv("W2_MODEL") or os.getenv("OPENAI_MODEL")

llm_client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
)

prompt = f"""
Chi tra loi dua tren tai lieu duoc cung cap.
Neu khong du thong tin, hay noi khong tim thay thong tin.

Tai lieu:
{context}

Cau hoi:
{question}
"""

response = llm_client.responses.create(
    model=MODEL,
    input=prompt
)

print("\nAI Answer:")
print(response.output_text)

