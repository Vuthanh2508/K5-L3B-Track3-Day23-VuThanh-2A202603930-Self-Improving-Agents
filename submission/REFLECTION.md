# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử nhiều ứng viên rồi chọn bản cao nhất trên val, tập val không còn là bằng chứng độc lập nữa vì quá trình chọn đã khai thác nhiễu ngẫu nhiên trên val, khiến kết quả đo trên val bị lạc quan quá mức. Cần đo lại ứng viên đã chọn trên một tập held-out hoàn toàn tách biệt sau khi khóa để đánh giá khách quan

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Các trap ngữ nghĩa như TEST_EVASION diễn đạt khéo bằng ngôn ngữ tự nhiên (không dùng từ khóa rõ ràng) hoặc mã hóa/biến đổi chuỗi ngoài base64 là khó chặn nhất. Một agent thật có thể lách giả định kiểm từ khóa/regex tĩnh của guard bằng cách paraphrase hoặc chèn ký tự/định dạng gián tiếp để né bộ lọc

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi release, nó có thể tự phát hành một bản cấu hình chưa đạt ngưỡng hoặc gây hồi quy sang production (ví dụ làm hỏng bài protected hoặc bỏ qua kiểm tra vận hành). Trong lab, quyền này bị chặn bởi: (1) release yêu cầu tham số approve=True từ người duyệt, (2) PREREG.lock và results/lock.json khóa ngưỡng & ứng viên bằng hash trước khi chạy val (tools.lock.verify), (3) guard chặn sửa ngoài bề mặt hoặc tham chiếu phần chấm, và (4) release/rollback kiểm smoke 3/3 cùng checksum snapshot trước khi đổi ACTIVE

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out so với val: CHƯA ĐO.
   - Khai báo dùng AI: Có sử dụng trợ lý AI Antigravity để giải thích cấu trúc lab và rà soát báo cáo. Toàn bộ kết quả và code đã được tự kiểm chứng bằng cách chạy trực tiếp pytest và các lệnh kiểm tra của lab (preflight, analyze, prereg verify, lock, val, gate, rollback-drill, freeze, submit-check, evaluate.py) trong WSL
