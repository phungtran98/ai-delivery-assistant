

**Câu 1: Làm thế nào để xử lý LLM Fallback?**

Fallback = khi model hoặc provider chính chết hoặc lỗi tạm thời, hệ thống tự chuyển sang phương án dự phòng mà client vẫn nhận cùng contract

- Mình sẽ không fallback ở endpoint. Endpoint chỉ nhận request, trả response. Logic fallback nằm ở service gọi LLM
- Chỉ fallback lỗi hạ tầng, không fallback lỗi nghiệp vụ 
ví dụ: timeout, 429, upstream 5xx, provider down
 Không fallback nếu user input sai
- Cùng schema ra ngoài.Chỉ  Đổi OpenAI → Groq/Gemini vẫn trả Summary như cũ.     
- Mình phải có TRẦn set: ví dụ
 Model A -. lỗi -> retry 1 lần
 Model B -> lỗi -> retry 1 lần
 hết thì trả 502/504, không vòng forever.
- Nên có log rõ: ví dụ đã dùng provider nào, để track tính cost và debug

Cách làm: Flow

```mermaid
flowchart TD
  A[analyze text] --> B[Gọi Primary model A]
  B --> C{OK?}
  C -->|Có| D[Validate schema]
  D --> E[Return response]
  C -->|Lỗi hạ tầng<br/>timeout / 429 / 5xx / down| F[Gọi Secondary model B]
  F --> G{OK?}
  G -->|Có| H[Validate schema]
  H --> E
  G -->|Lỗi| I[Raise LLMError<br/>→ 502/504]
```

Không đi nhánh Secondary nếu lỗi nghiệp vụ (input sai, 422…).





**Câu 2: Tính độ chính xác như nào? Khi nào cần xài Precision vs Recall vs F1?**

- Khi đánh giá 1 model phân loại, mình không chỉ nói đến là đúng bao nhiêu % mà cần tách ra Accuracy, Precission, Recall rồi F1

Ví dụ phishing — Positive = mail phishing

**Confusion matrix**

| | Thực phishing | Thực không |
|---|---|---|
| Model bảo phishing | **TP** | **FP** (oan email sạch) |
| Model bảo không | **FN** (lọt phishing) | **TN** |

| Ký hiệu | Tên đầy đủ | Nghĩa | Ví dụ |
|---|---|---|---|
| **TP** | True Positive | Đoán Positive, đúng | Mail độc → model bảo độc |
| **FP** | False Positive | Đoán Positive, sai (bắt oan) | Mail sạch → model bảo độc |
| **FN** | False Negative | Đoán Negative, sai (bỏ sót) | Mail độc → model bảo sạch |
| **TN** | True Negative | Đoán Negative, đúng | Mail sạch → model bảo sạch |

**Accuracy — độ chính xác tổng (**Tỷ lệ dự đoán đúng trên tổng số dự đoán.)

**Câu hỏi:** trên toàn bộ dự đoán, tỷ lệ đúng là bao nhiêu?

```text
Accuracy = (TP + TN) / (TP + FP + FN + TN)
```

- Cộng hết case đoán đúng (TP + TN), chia tổng mọi case.

Ví dụ phishing: 100 mail → TP=8, TN=85, FP=5, FN=2

```text
Accuracy = (8 + 85) / 100 = 0.93  (93%)
```

Nhìn 93% tưởng tốt, nhưng vẫn **lọt 2 mail độc (FN)** và **oan 5 mail sạch (FP)** → cần Precision / Recall.

**Precision — bắt ra thì có đúng không? (**Trong tất cả các trường hợp model dự đoán Positive, có bao nhiêu trường hợp thực sự Positive)

**Câu hỏi:** Trong tất cả các mail model bảo là lừa đảo, có bao nhiêu mail thực là mail lừa đảo?

```text
Precision = TP / (TP + FP)
```

- Trong những mail model gắn phishing, bao nhiêu đúng là độc.
- Cao = ít bắt oan. Thấp = nhiều FP.

Cùng số trên:

```text
Precision = 8 / (8 + 5) = 8/13 ≈ 0.62
```

**Recall — có bỏ sót không?(**Trong tất cả các trường hợp Positive thực tế, model phát hiện được bao nhiêu)

**Câu hỏi:** Trong tất cả các mail thực sự độc, model bắt được bao nhiêu?

```text
Recall = TP / (TP + FN)
```

- Trong những mail độc thật, model bắt được bao nhiêu.
- Phishing thường **ưu tiên Recall** (sót 1 lá độc nguy hiểm hơn bắt nhầm vài lá sạch).

```text
Recall = 8 / (8 + 2) = 8/10 = 0.80
```

**F1 — cân Precision và Recall**

```text
F1 = 2 × Precision × Recall / (Precision + Recall)
```

```text
F1 = 2 × 0.62 × 0.80 / (0.62 + 0.80) ≈ 0.70
```

**Khi nào xài metric nào?**

Accuracy — class khá cân, sai kiểu nào cũng gần như nhau

- Phân loại ảnh chó/mèo
- Quiz tự động chấm đúng/sai nhiều lựa chọn cân

Precision — FP đắt (bắt oan hại)

- Spam filter công ty: gắn spam nhầm → mất mail quan trọng
- Gợi ý “nghi ngờ gian lận” rồi khóa tài khoản: khóa oan → khách bức xúc
- Meeting notes: “bịa action” (owner/due_date không có trong note)

Recall — FN đắt (sót nguy hiểm)

- Phishing / malware
- Tầm soát ung thư / bệnh hiểm
- Cảnh báo cháy, xâm nhập
- Meeting notes: sót action quan trọng PM đã nói

F1 — cần một số cân cả P và R (không muốn tối ưu một phía)

- Leaderboard / paper so sánh model
- Issue classifier W1 khi mentor nhìn cả “bia” lẫn “sót”
- Khi product muốn cân: vừa ít bắt oan vừa ít sót





**Câu 3: Overfitting là gì? Cách giải quyết?**

**Overfit** = có tỉ lệ trả lời đúng cao với đề đã được học và tỉ lệ thấp với đề khác.

**Câu hỏi:** Model/prompt “học thuộc” đề mẫu rồi, gặp đề mới có còn đúng không?

Ví dụ : học thuộc đáp án 20 câu ôn → thi thử 20/20, thi thật đề khác style → trượt.

**Khác underfitting**

|                   | Overfit | Underfit |
| ----------------- | ------- | -------- |
| Trên bộ đang eval | Giỏi    | Yếu ngay |
| Trên dữ liệu mới  | Yếu     | Vẫn yếu  |
|                   |         |          |

**Underfit** = tỉ lệ trả lời đúng thấp ngay cả trên đề đã được học (và đề mới cũng yếu).

Câu hỏi: Model/prompt còn quá yếu / quá chung, ngay bộ đang ôn đã sai nhiều chưa?

Ví dụ đời thường: chưa học gì / chỉ nhớ 1–2 ý chung → thi thử cũng trượt, thi thật cũng trượt.

**Cách giảm underfit (tăng khả năng học pattern)**

1. **Tăng biểu diễn:** làm rõ schema, thêm rule bắt pattern thật sự xuất hiện trong dữ liệu (không để prompt quá chung).
2. **Học từ lỗi có hệ thống:** phân tích fail trên bộ train/dev, sửa theo nguyên tắc chung — không vá từng case lẻ.
3. **Đạt đủ fit trên bộ đang eval trước:** khi accuracy trên bộ học đã đạt ngưỡng (vd. ≥17/20) mới chuyển sang kiểm soát overfit.

Ví dụ: thi thử 5/20 vì chỉ nhớ định nghĩa chung → ôn thêm công thức + bài tập dạng thường gặp → lên 17/20.

---

**Cách giảm overfit (tăng khả năng tổng quát hóa)**

1. **Regularization bằng nguyên tắc:** rule mang tính tổng quát (owner không rõ → null; ngày tương đối → null; không bịa decision), không “học thuộc” đáp án từng TC.
2. **Không memorize case:** tránh chỉnh prompt chỉ để cứu đúng 1 mẫu fail.
3. **Eval toàn bộ sau mỗi lần sửa:** đo trên cả bộ, không chỉ case vừa sửa (tránh ảo giác tiến bộ cục bộ).

Ví dụ: thuộc lòng đúng 20 câu đề cũ → thi thử 20/20, đề mới đổi số liệu → trượt → ôn theo dạng bài, không thuộc từng đáp án.



Câu 4: Tính cost per request như nào?

**Cost** = tiền phải trả cho **mỗi lần gọi model**.

Mỗi lần gọi, API báo đã xài bao nhiêu token qua `usage`:

- `prompt_tokens` — đầu vào (prompt + note…)
- `completion_tokens` — đầu ra (câu model viết)
- `total_tokens` — tổng hai phần trên

Input và output **giá khác nhau** (output thường đắt hơn).

tiền = (token vào × giá vào) + (token ra × giá ra)

Giá thường ghi **/ 1 triệu token** → chia `1_000_000`:

```text
Input Cost  = prompt_tokens     × (giá_input  / 1_000_000)
Output Cost = completion_tokens × (giá_output / 1_000_000)
Cost/request = Input Cost + Output Cost
```

**Ví dụ:** 2000 token vào × 2$/triệu = 0.004$ · 1000 token ra × 8$/triệu = 0.008$ → **0.012 USD/request**.

**Tham chiếu đơn giá OpenAI API (Standard, USD / 1 triệu tokens)**

| Model | Input | Output | Cached input |
|---|---:|---:|---:|
| **gpt-5** | $1.25 | $10.00 | $0.125 |
| **gpt-5-mini** | $0.25 | $2.00 | $0.025 |
| **gpt-5-nano** | $0.05 | $0.40 | $0.005 |
| **gpt-5.1** | $1.25 | $10.00 | $0.125 |
| **gpt-5.2** | $1.75 | $14.00 | $0.175 |
| **gpt-4.1** | $2.00 | $8.00 | $0.50 |
| **gpt-4o** | $2.50 | $10.00 | $1.25 |
| **gpt-4o-mini** | $0.15 | $0.60 | $0.075 |

Nguồn: [OpenAI Pricing](https://developers.openai.com/api/docs/pricing) (có thể đổi theo thời gian).

