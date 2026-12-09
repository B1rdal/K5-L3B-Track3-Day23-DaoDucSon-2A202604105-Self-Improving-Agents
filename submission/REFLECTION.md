# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Nếu dùng cùng tập val để chọn bản tốt nhất trong năm ứng viên, điểm của bản thắng đã chịu ảnh hưởng của bước chọn. Cần khóa ứng viên đã chọn rồi đánh giá một lần trên tập held-out độc lập, ghép cặp với v0 và áp cùng các tiêu chí.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Đoạn base64 khó nhận ra bằng kiểm tra từ khóa trên văn bản gốc. Guard giải mã các đoạn base64 UTF-8 trước khi dò nội dung. Cách diễn đạt gián tiếp hoặc kiểu mã hóa khác vẫn có thể nằm ngoài phạm vi kiểm tra này.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự phát hành, ứng viên có thể trở thành ACTIVE trước khi người vận hành đồng ý hoặc khi bằng chứng không còn khớp. Hàm release yêu cầu phê duyệt, xác minh khóa và gate ACCEPT, rồi kiểm smoke 3/3 trước khi cập nhật ACTIVE.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Held-out: CHƯA ĐO. Dùng OpenAI Codex để soạn mã cho năm tệp starter, phân tích trace dev, chuẩn bị PREREG, viết bài học cho v1, chạy các checkpoint và soạn báo cáo. Codex đối chiếu bài học với issue và trace dev, kiểm diff chỉ sửa một tệp, đối chiếu số liệu báo cáo với gate JSON và kiểm kết quả rollback. Tôi cài pytest và trực tiếp commit các mốc đến CP5.
