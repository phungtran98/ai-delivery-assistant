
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

# Du lieu dau vao
texts = [
    "Tôi thích học Python",
    "Tôi yêu thích lập trình Python",
    "Hôm nay trời mưa"
]

# Chuyen van ban thanh vector
embeddings = model.encode(texts)

# Hien thi ket qua
for i in range(len(texts)):
    print("Van ban:", texts[i])
    print("Vector:", embeddings[i][:5])
    print("So chieu:", len(embeddings[i]))
    print()


score12 = util.cos_sim(embeddings[0], embeddings[1])
score13 = util.cos_sim(embeddings[0], embeddings[2])
score23 = util.cos_sim(embeddings[1], embeddings[2])

print("Cau 1 va 2:", score12.item())
print("Cau 1 va 3:", score13.item())
print("Cau 2 va 3:", score23.item())


# Cau tim kiem cua nguoi dung
query = "Hướng dẫn lập trình Python"

# Chuyen query thanh vector
query_embedding = model.encode(query)

# Hien thi ket qua
print("\n\nQuery:", query)
print("Vector:", query_embedding[:5])
print("So chieu:", len(query_embedding))



results = []

for i in range(len(texts)):
    score = util.cos_sim(
        query_embedding, embeddings[i]
    ).item()

    results.append((texts[i], score))

# Sap xep diem tu cao xuong thap
results.sort(key=lambda x: x[1], reverse=True)

# In ket qua
print("\nKet qua tim kiem:")
for text, score in results:
    print(text, ":", round(score, 4))

top_k = 2

print("\nTop 2 ket qua:")
for text, score in results[:top_k]:
    print(text, ":", round(score, 4))


# Khoi tao Vector Database
client = QdrantClient(path="./vector_db")

# Tao Collection neu chua ton tai
if not client.collection_exists("documents"):
    client.create_collection(
        collection_name="documents",
        vectors_config=VectorParams(
            size=384,
            distance=Distance.COSINE
        )
    )

# Luu du lieu vao Vector Database
for i in range(len(texts)):
    client.upsert(
        collection_name="documents",
        points=[
            PointStruct(
                id=i,
                vector=embeddings[i].tolist(),
                payload={"text": texts[i]}
            )
        ]
    )

# Tim kiem Top 2
results_db = client.query_points(
    collection_name="documents",
    query=query_embedding.tolist(),
    limit=2
).points

# Hien thi ket qua
print("\nVector Database Results:")

for result in results_db:
    print(
        result.payload["text"],
        ":",
        round(result.score, 4)
    )

client.close()    



# Sparse Search
query_words = set(query.lower().split())

sparse_results = []

for text in texts:
    text_words = set(text.lower().split())

    score = len(query_words & text_words) / len(query_words)

    sparse_results.append((text, score))

sparse_results.sort(
    key=lambda x: x[1], reverse=True
)

print("\nSparse Search Results:")

for text, score in sparse_results:
    print(text, ":", round(score, 4))




# Hybrid Search
sparse_dict = dict(sparse_results)
dense_dict = dict(results)

hybrid_results = []

for text in texts:
    sparse_score = sparse_dict[text]
    dense_score = dense_dict[text]

    score = (sparse_score + dense_score) / 2

    hybrid_results.append((text, score))

# Ranking
hybrid_results.sort(
    key=lambda x: x[1], reverse=True
)

print("\nHybrid Search Results:")

for text, score in hybrid_results:
    print(text, ":", round(score, 4))





# Lab 6 - Multilingual Search

# Tai lieu tieng Anh
english_texts = [
    "I like learning Python",
    "Python programming tutorial",
    "It is raining today"
]

# Tao embedding cho tai lieu
english_embeddings = model.encode(english_texts)

# Cau tim kiem tieng Viet
vn_query = "Hướng dẫn lập trình Python"

vn_embedding = model.encode(vn_query)

# Tinh do tuong dong
multilingual_results = []

for i in range(len(english_texts)):
    score = util.cos_sim(
        vn_embedding, english_embeddings[i]
    ).item()

    multilingual_results.append(
        (english_texts[i], score)
    )

# Ranking
multilingual_results.sort(
    key=lambda x: x[1], reverse=True
)

# Hien thi ket qua
print("\nMultilingual Search Results:")

for text, score in multilingual_results:
    print(text, ":", round(score, 4))
