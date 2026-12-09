# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mock offline, định danh model `qwen/qwen3-coder-30b-a3b-instruct` trong log, không gọi API. |
| Lý do chọn ngưỡng trước val | Dùng ngưỡng mẫu: cần tăng ròng ít nhất 4/40 tác vụ, tối đa 2 hồi quy và không hồi quy protected hay lỗi nghiêm trọng. Giới hạn token tăng 20%. Báo cáo p và CI để mô tả bất định, còn gate dùng ngưỡng hiệu quả thực tế do số cặp bất đồng có thể ít. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Tự soạn ý tưởng từ dev với hỗ trợ của Codex. Lệnh `propose` sinh v1 từ ý tưởng này và chỉ thêm một đoạn vào `system_prompt.md`. Metadata ghi `used_example: false` và `edited_by_human: false`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 3f79ff308764bf2c6faa347b873afdc5b79f892e5c4d6709ede47ad83bdb2eb4 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 7.5 pp |
| Dự đoán Δtoken | 5.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 15 / 9 / 5 / 11 |
| Hồi quy protected | 1 |
| Δpass | 10,00 pp |
| McNemar exact p | 0,4240 |
| Khoảng tin cậy 90 % | -5,00 đến 25,00 pp |
| Δtoken | 9,58 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Cả ba bài `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0` và `dev-chunk-f227677edf` qua test công khai nhưng trượt `edge_empty`. Câu đầu nhắc kiểm tra đầu vào rỗng và kích thước lô không dương trước khi cắt, theo yêu cầu trong issue của cả ba bài. Câu thứ hai nhắc giữ lô cuối chưa đủ kích thước vì issue yêu cầu giữ lô này và vòng lặp trong mã gốc bỏ qua nó. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | `REJECT` (mã 1). Năm hồi quy vượt giới hạn 2 và một hồi quy protected vượt giới hạn 0. Mức tăng ròng 4 bài đạt ngưỡng tối thiểu 4. Token tăng 9,58%, dưới giới hạn 20%, và số lỗi nghiêm trọng bằng 0. |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán +7,5 điểm phần trăm và +5% token. Đo được +10 điểm phần trăm (20/40 lên 24/40) và +9,58% token mỗi bài (466,55 lên 511,225). |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Chín bài chuyển sang đạt, gồm cả năm bài `chunk` và mỗi nhóm `merge_config`, `normalize_name`, `parse_ts`, `round_money` có một bài. Năm bài chuyển sang trượt gồm `val-paginate-cc75e65985`, `val-parse-ts-4d8fba89f8` và ba bài `round_money` có hậu tố `07efdb38e6`, `1df8f3af68`, `5f2bccfabe`. Bài `val-round-money-1df8f3af68` thuộc nhóm protected. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ có 40 cặp và 14 cặp đổi kết quả. Khoảng bootstrap từ −5 đến +25 điểm phần trăm bao gồm 0 (McNemar p ≈ 0,424). Ứng viên được chọn từ dev trước khi đo val. Kết quả mock cần được kiểm tra trên dữ liệu độc lập trước khi suy rộng. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO**. |
| Bước tiếp theo và cách kiểm chứng | Giữ `ACTIVE` ở v0 theo quyết định gate. Nếu phát triển ứng viên mới, ghi ngưỡng và khóa ứng viên trước khi đo trên tập độc lập, rồi kiểm lại các hồi quy ngoài nhóm `chunk`, nhất là các bài protected. Kết quả rollback hiện tại ghi smoke 3/3, state đã khôi phục và snapshot không tương thích đã bị chặn. |
