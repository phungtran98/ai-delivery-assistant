# Dự toán staging W7 Fargate đến thứ Hai

Giả định chạy liên tục tại Singapore từ chiều thứ Tư **30/12/2026** đến hết thứ Hai **04/01/2027** theo giờ Việt Nam, làm tròn **130 giờ**. Một task ARM64 0.5 vCPU và 1 GiB RAM chạy thường trực, lượng người dùng thấp, PostgreSQL có dữ liệu mẫu. Đơn giá AWS On-Demand bằng USD, tra từ AWS Price List API theo `ap-southeast-1`.

| Hạng mục | Đơn giá Singapore | 130 giờ |
|---|---:|---:|
| ECS Fargate ARM64 | 0.5 × $0.04045/vCPU-giờ + 1 × $0.00442/GiB-giờ | $3.20 |
| Một public IPv4 cho task ECS | $0.005/giờ | $0.65 |
| ALB nội bộ | $0.0252/giờ + $0.008/LCU-giờ theo lưu lượng | $3.28 + LCU |
| RDS PostgreSQL `db.t4g.micro` Single-AZ | $0.025/giờ | $3.25 |
| RDS gp3 20 GB | 20 × $0.138/GB-tháng, quy đổi 730 giờ/tháng | $0.49 |
| **Tổng cơ bản** | Tạm tính theo 130 giờ của các hạng mục trên | **$10.87** |

**Ngân sách ước tính: $11–13** cho staging ít traffic, đã dự trù phần nhỏ cho ALB LCU, CloudFront/S3, Lambda/HTTP API, ECR, logs và Secrets Manager. Ước tính chưa gồm API model, thuế, lưu lượng tăng đột biến, CPU credit RDS vượt mức, hoặc task phụ chồng thời gian trong deploy. Hạ tầng chạy quá hạn sẽ tiếp tục tính phí. [Fargate](https://aws.amazon.com/fargate/pricing/) · [IPv4](https://aws.amazon.com/vpc/pricing/) · [ALB](https://aws.amazon.com/elasticloadbalancing/pricing/) · [RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/)

Mỗi giờ giảm chạy ECS tiết kiệm khoảng **$0.030** cho task và IPv4. ALB và RDS vẫn khoảng **$0.050/giờ** khi tồn tại và đang chạy, cộng storage. Sau buổi review, tắt CD và destroy stack theo [checklist](W7_DEPLOY_STEP_BY_STEP.md#4-dừng-cuối-đợt-review). Giờ kết thúc là giả định dự toán, cần thao tác dọn stack để ngừng tính phí.
