# DeepLearning.AI – Vector Databases (giải thích cho người mới)

Nguồn khóa: [Vector Databases: from Embeddings to Applications](https://www.deeplearning.ai/courses/vector-databases-embeddings-applications)

Giảng viên: Sebastian Witalec (Weaviate). Khoảng 1 giờ, 8 video ngắn + vài bài lab.

File này viết lại **bằng lời dễ hiểu** cho người mới. Không phải chép transcript video. Lab trong khóa dùng Weaviate; bài W3 của bạn dùng Postgres + **pgvector** — ý tưởng giống, công cụ khác.

---

## Đọc trước 2 phút (hình dung toàn bộ)

Giả sử bạn có **15 tờ ghi chú dự án** (ALPHA, BETA, GAMMA). Sếp hỏi:

> “Ngày UAT của Project Alpha là khi nào?”

Cách cũ (tìm theo từ khóa): máy chỉ tìm đúng chữ `UAT`, `Alpha`… Đổi cách hỏi (“ngày nghiệm thu Alpha?”) là dễ trượt.

Cách khóa này dạy (**tìm theo nghĩa**):

1. Biến mỗi tờ ghi chú thành một **danh sách số** (gọi là **embedding**).
2. Cất các danh sách số đó vào **cơ sở dữ liệu vector**.
3. Câu hỏi cũng biến thành danh sách số.
4. Máy tìm **5 tờ gần nghĩa nhất** với câu hỏi (**top-5**).
5. (Tuần sau W4) Đưa 5 tờ đó cho ChatGPT để trả lời có căn cứ.

**W3 chỉ làm bước 1→4.** Chưa cần ChatGPT trả lời.

Từ khó → nghĩa đơn giản:

| Từ trong khóa | Nghĩa đơn giản |
|---|---|
| **Embedding** | “Vân tay số” của một đoạn chữ — đoạn cùng nghĩa thì vân tay gần nhau |
| **Vector** | Một dãy số, ví dụ `[0.12, -0.45, …]` (rất dài) |
| **Similarity** | Đo hai vân tay gần hay xa |
| **Top-k** | Lấy k kết quả gần nhất (W3: k = 5) |
| **Chunk** | Một miếng cắt từ tài liệu (W3: file ngắn → thường cả file = 1 miếng) |
| **Vector database** | Chỗ lưu vân tay số + thông tin kèm (tên file, dự án…) và biết tìm “gần nghĩa” |
| **Metadata** | Thông tin kèm theo, ví dụ `project_id = ALPHA` |
| **RAG** | Tìm đoạn liên quan trước → mới nhờ AI trả lời (W4) |
| **Trade-off** | Đánh đổi: chọn A thì được cái này, mất cái kia |

---

## Mục lục 8 bài (học gì / làm gì)

| # | Tên bài trong khóa | Nói đơn giản | W3 cần không? |
|---|---|---|---|
| 1 | Introduction | Vì sao cần tìm theo nghĩa | Đọc lướt |
| 2 | Vector Representations | Embedding lấy từ đâu | **Có** |
| 3 | Similarity Search | Làm sao biết đoạn nào “gần” | **Có** |
| 4 | Approximate Nearest Neighbours | Tìm nhanh khi dữ liệu rất nhiều | Hiểu ý là đủ |
| 5 | Vector Databases | Lưu và query thế nào | **Có** |
| 6 | Sparse / Dense / Hybrid | Tìm theo từ vs theo nghĩa | Đọc để biết |
| 7 | Multilingual Search | Hỏi tiếng này, tìm đoạn tiếng khác | Không bắt buộc |
| 8 | Conclusion | Khi nào nên dùng | Có (phần trade-off) |

**Thứ tự xem video cho W3:** bài 2 → 3 → 5, rồi lướt bài 4.

---

## 1. Introduction — bài toán là gì?

**ChatGPT không tự nhớ file trong máy bạn.** Mỗi lần hỏi, bạn phải đưa nội dung liên quan vào.

Nếu mỗi câu hỏi đều nhét cả 15 file vào prompt → dài, đắt, chậm, dễ loạn.

Giải pháp: **chỉ lấy vài đoạn thật liên quan** rồi mới hỏi AI. Để biết đoạn nào liên quan → dùng embedding + vector DB.

W3 thêm một luật an toàn: người chỉ được tìm trong **đúng một dự án** (ví dụ chỉ ALPHA), không được “lỡ” lấy giấy của BETA.

---

## 2. Embedding — “vân tay số” của đoạn chữ

### Ví dụ đời thường

Trên bản đồ, Hà Nội và Hải Phòng “gần” nhau hơn Hà Nội và Cần Thơ. Embedding cũng vậy: mỗi đoạn chữ được đặt vào một “bản đồ số” nhiều chiều. Đoạn cùng chủ đề nằm gần nhau.

Ví dụ ý (số bịa cho dễ hình dung):

- “Ngày UAT Alpha là 20/11” → vector gần với
- “Alpha sign-off UAT: 2026-11-20”

dù chữ không giống hệt.

### Bạn không tự vẽ bản đồ đó

Khóa có ví dụ kiểu “nén ảnh chữ số rồi giải nén” để giải thích ý embedding. **Bạn không cần làm vậy.**

Thực tế W3:

```text
đoạn chữ  →  gọi API embedding  →  nhận về một mảng số dài
```

Việc của bạn:

1. Đọc 15 file theo `manifest.json`.
2. Cắt thành chunk (file kit rất ngắn → thường **1 file = 1 chunk**).
3. Gọi API lấy embedding.
4. Lưu vào DB: chữ gốc + embedding + `doc_id` + `project_id` + vị trí nguồn.

**Chốt sớm:** dùng model embedding nào, vector dài bao nhiêu số (ví dụ 1536). Cột trong Postgres phải khớp độ dài đó.

---

## 3. Similarity Search — đo “gần” thế nào?

Có embedding của **câu hỏi** và embedding của **mỗi đoạn tài liệu**. Cần xếp hạng: đoạn nào gần câu hỏi nhất.

Ba cách đo hay gặp (chỉ cần hiểu ý):

| Tên | Hình dung | Số thế nào là “gần”? |
|---|---|---|
| **L2 (Euclidean)** | Thước đo khoảng cách trên bản đồ | **Nhỏ** hơn = gần hơn |
| **Dot product** | Hai mũi tên cùng hướng thì tích lớn | **Lớn** hơn = gần hơn (thường khi đã chuẩn hóa) |
| **Cosine** | Chỉ quan tâm **hướng** hai mũi tên, ít quan tâm độ dài | Thường dùng cho text |

**Top-5:** lấy 5 đoạn gần nhất. Bài W3 chấm **Recall@5** = trong 20 câu hỏi, có bao nhiêu câu mà **tài liệu đúng** nằm trong 5 đoạn đó. Đạt khi ≥ 80% (ít nhất 16/20).

Bạn chọn **một** cách đo, dùng nhất quán, và nói rõ khi nộp bài.

---

## 4. ANN — tìm nhanh khi có hàng triệu đoạn

### Cách chậm nhưng đúng (KNN)

So câu hỏi với **từng** đoạn một. 15 đoạn → không sao. 1 triệu đoạn → chậm.

### Cách nhanh hơn một chút (ANN)

Không so hết mọi điểm. Đi theo “lối tắt” trên đồ thị điểm gần nhau (khóa nói NSW / HNSW).

Hình dung: tìm nhà trên thành phố lớn — bạn không gõ cửa mọi nhà; bạn hỏi dần theo khu, theo đường.

**Đánh đổi (trade-off):** nhanh hơn, nhưng đôi khi **không** đúng 100% là điểm gần nhất tuyệt đối.

**Với W3:** 15 tài liệu → cách so hết vẫn ổn. Biết ANN để trả lời mentor: “production data lớn mới cần index kiểu này.”

---

## 5. Vector database — không chỉ là đống số

Một vector DB (hoặc Postgres + pgvector) thường làm 3 việc:

1. **Lưu** đoạn chữ + embedding + thông tin kèm (`doc_id`, `project_id`…).
2. **Tìm** các embedding gần câu hỏi.
3. **Lọc** theo điều kiện (ví dụ chỉ project ALPHA).

Lab khóa = Weaviate. Bài bạn = Docker Postgres đã có sẵn trong repo:

```bash
docker compose up -d db
```

Rồi bật extension `vector`, tạo bảng chunk.

### Luật vàng W3 (dễ trượt nếu sai)

Lọc `project_id` **ngay trong câu SQL**, cùng lúc với tìm gần.

- Đúng: “Trong **ALPHA**, lấy 5 đoạn gần nhất.”
- Sai: “Lấy 5 đoạn gần nhất **cả kho**, rồi bỏ đoạn không phải ALPHA.”  
  → Có thể vừa chậm vừa **lộ** nội dung dự án khác trước khi lọc.

Luồng W3:

```text
câu hỏi + project_id
   → tạo embedding cho câu hỏi
   → SQL: WHERE project_id = ... ORDER BY gần LIMIT 5
   → trả về chữ + doc_id + metadata
```

---

## 6. Sparse vs Dense vs Hybrid — ba kiểu “tìm”

| Kiểu | Giống | Giỏi việc gì | Kém việc gì |
|---|---|---|---|
| **Sparse** (từ khóa, BM25…) | Ctrl+F thông minh | Đúng mã số, tên riêng, từ khớp | Đổi cách nói là trượt |
| **Dense** (embedding) | Tìm theo nghĩa | “UAT date” ≈ “ngày nghiệm thu” | Đôi khi kém với mã máy lạ |
| **Hybrid** | Trộn cả hai | Cần vừa nghĩa vừa từ khóa | Khó chỉnh hơn |

**W3 làm Dense.** Bộ câu hỏi trong kit hợp kiểu tìm theo nghĩa trên tài liệu ngắn.

---

## 7. Multilingual — hỏi một ngôn ngữ, tìm ngôn ngữ khác

Một số model embedding đặt nhiều tiếng vào cùng “bản đồ”. Hỏi tiếng Việt vẫn có thể gần đoạn tiếng Anh cùng nghĩa.

W3 gold và tài liệu đang tiếng Anh → **không bắt buộc** làm multilingual. Chỉ cần biết: chất lượng search phụ thuộc **model embedding**, không phải “Postgres hay Weaviate”.

---

## 8. Kết — khi nào dùng? Trade-off là gì?

**Nên dùng** khi cần tìm theo nghĩa, hoặc chuẩn bị RAG (AI trả lời dựa trên đoạn đã tìm).

**Chưa cần** khi chỉ khớp đúng một chuỗi cố định trên vài dòng text.

### Trade-off phải giải thích khi nộp W3

Trade-off = **đánh đổi**. Ví dụ đời thường: mang ô thì khỏi ướt, nhưng tay bận và cồng kềnh.

Trong W3:

| Bạn chọn | Được gì | Mất / rủi ro gì |
|---|---|---|
| Chunk **to** | Một đoạn chứa nhiều ý | Dễ “lẫn” nhiều chủ đề trong một kết quả |
| Chunk **nhỏ** | Khớp đúng chỗ hơn | Fact nằm miếng khác → dễ bỏ sót |
| **Top-k lớn** (ví dụ 10) | Dễ bắt trúng tài liệu đúng hơn | Nhiều đoạn thừa, ồn |
| **Top-k nhỏ** (ví dụ 3) | Gọn, sạch | Dễ miss tài liệu đúng |
| Cosine hay L2 | Thứ tự xếp hạng có thể khác nhau ở case sát nút | Phải chọn một và giữ nhất quán |

**Thực tế kit:** mỗi file chỉ khoảng vài chục từ → chunk “to” theo gợi ý 500–800 token vẫn thường = **cả file**. Điểm then chốt để đạt điểm là: **embed đúng**, **filter đúng project**, **đo Recall@5**.

---

## Nhìn checklist W3 bằng ngôn ngữ khóa học

| Ý trong khóa | Việc bạn làm trong repo |
|---|---|
| Tạo embedding | Script ingest gọi API embed |
| Lưu vector + metadata | Bảng Postgres/pgvector |
| Similarity + top-5 | Câu SQL tìm gần, `LIMIT 5` |
| Lọc theo dự án | `WHERE project_id = ...` trong SQL |
| Kiểm tra chất lượng | Script chạy 20 câu `retrieval_gold.json`, tính Recall@5 |
| Lab Weaviate | Chỉ để học ý; **không** bắt buộc cài Weaviate |

---

## Bạn làm gì tiếp theo?

1. Xem video bài **2, 3, 5** (lướt 4).
2. Đọc thêm [OpenAI Retrieval](https://platform.openai.com/docs/guides/retrieval).
3. Làm theo `timeline_checklist/w3.md`: bật Docker DB → tạo bảng → ingest 15 file → API `/search` → đo Recall@5.

Không sửa file đáp án trong `data/evaluation/`. Không commit file `.env` hay API key.
