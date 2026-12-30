# Week 7 — Sơ đồ kiến trúc và workflow

Nguồn Mermaid của Hình 1–3 trong bản nháp review kỹ thuật W7. Hình 1–2 mô tả runtime staging. Hình 3 mô tả quy trình phát hành theo tag trong bản 80acfb7.

## 1. Kiến trúc runtime

```mermaid
flowchart TB
    U["Member và PM<br/>Trình duyệt"] -->|"HTTPS và ACM"| C["CloudFront"]
    C -->|"React và assets"| S["S3 private<br/>CloudFront OAC"]
    C -->|"/api/* qua VPC Origin"| L
    subgraph V["VPC ở Singapore"]
      L["ALB nội bộ"] -->|"HTTP 8000"| A["ECS Fargate<br/>FastAPI, 1 task ARM64"]
      A -->|"TLS 5432"| D["RDS PostgreSQL 16<br/>pgvector, Single-AZ"]
    end
    A -->|"HTTPS và service token"| J["HTTP API Gateway<br/>Lambda Mock Jira read-only"]
    A -->|"HTTPS"| M["Model API<br/>Embedding và sinh nội dung"]
```

## 2. Luồng báo cáo và phân quyền

```mermaid
sequenceDiagram
    autonumber
    participant U as UI Member và PM
    participant A as FastAPI
    participant D as RDS và pgvector
    participant J as Mock Jira
    participant M as Model API
    U->>A: Đăng nhập
    A->>D: Đọc hash mật khẩu, lưu hash access token
    A-->>U: Bearer token
    U->>A: Generate draft kèm token, sprint và kỳ báo cáo
    alt Token và project hợp lệ
      A->>M: Embedding của truy vấn
      A->>D: Tìm đoạn tài liệu theo project
      A->>J: Đọc issue trong sprint với service token
      A->>M: Sinh nháp có căn cứ từ nguồn thu thập
      A->>D: Lưu phiên bản nháp và nguồn
      A-->>U: Trả báo cáo và generation run ID
      U->>A: Member submit, PM duyệt và gửi mô phỏng
      A->>D: Kiểm phiên bản, role và lưu sự kiện
    else Token sai hoặc ngoài project
      A-->>U: HTTP 401 hoặc 403
    end
```

## 3. Luồng CI/CD staging

```mermaid
flowchart TB
    P["Pull request vào w7"] --> C["CI"]
    T["Push tag w7-v*"] --> C
    C --> G{"Tag hợp lệ và deploy đã bật?"}
    G -->|Không| Z["Dừng sau CI"]
    G -->|Có| A["Lưu image ECR, ZIP Lambda và frontend"]
    A --> D["Lambda → bootstrap RDS → ECS → frontend"]
    D --> V["Kiểm tra staging và ghi release.json"]
```
