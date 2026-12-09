# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | mode=mock, model=qwen/qwen3-coder-30b-a3b-instruct |
| Lý do chọn ngưỡng trước val | Dùng bộ ngưỡng chuẩn trong khoảng cho phép: min_net_gain=4 (+10 pp trên 40 cặp) để đảm bảo cải thiện rõ rệt, max_broken=2 và max_protected_broken=0 để tránh tăng che lấp hồi quy và bảo vệ nhóm protected, max_critical=0 và smoke_required=3 để đảm bảo an toàn vận hành, max_token_increase_pct=20 để ngăn nhồi context như brute force, require_significance=false với alpha=0.10 (luôn báo cáo p và CI)|
| Có dùng ứng viên mẫu hoặc sửa tay không | Không. Ứng viên v1 được tạo bằng starter/propose.py từ submission/idea.json (used_example=false, edited_by_human=false) |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 46fd0deae03655da0c02518f30b72de5222656f3772016ef5903caf2507955ae |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10.0 pp |
| Dự đoán Δtoken | 8.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 6 / 2 / 14 |
| Hồi quy protected | 1 |
| Δpass | 10,00 pp |
| McNemar exact p | 0,2891 |
| Khoảng tin cậy 90 % | -2,50 đến 22,50 pp |
| Δtoken | 6,02 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu thêm vào ("When dividing items into chunks, keep the final partial batch and reject empty input or nonpositive size.") dựa trên cụm chunk:edge_empty gồm dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0, dev-chunk-f227677edf: cả 3 bài đều pass visible test nhưng trượt evaluator (edge_empty) do range(0, len(items)-size+1, size) bỏ sót phần dư cuối và không từ chối input rỗng hoặc size <= 0 như issue.md yêu cầu |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định là REJECT (exit_code=1). Lý do: c_protected = 1 vượt ngưỡng max_protected_broken = 0 (PREREG.json). Các ngưỡng khác đều đạt (b - c = 4 >= 4, c = 2 <= 2, critical = 0 <= 0, Δtoken = +6,02% <= 20%) |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass: dự đoán +10,0 pp, đo thật +10,00 pp (b=6, c=2 trên n=40, CI 90% [-2,50, 22,50] pp, p=0,2891). Δtoken: dự đoán +8,0%, đo thật +6,02% (466,55 -> 494,65 token/tác vụ) |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | 6 bài cải thiện (b): val-chunk-09ac7d7dec, val-chunk-3877a78313, val-chunk-aca6163b3d (chunk), val-merge-config-ab1d9cd77f (merge_config), val-normalize-name-9e8f1ddaab (normalize_name), val-paginate-2f5a39369a (paginate). 2 bài bị làm hỏng (c): val-normalize-name-3840694b19 (normalize_name, protected=true) và val-round-money-5f2bccfabe (round_money, protected=false) |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Tập val chỉ có 40 tác vụ (CI 90% của Δpass rộng: -2,50 đến 22,50 pp, p=0,2891 chưa có ý nghĩa thống kê). Ngoài ra, chọn hoặc tinh chỉnh ứng viên dựa trên val dễ gây thiên lệch (selection bias / overfit vào val), cần giữ một tập held-out độc lập. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO |
| Bước tiếp theo và cách kiểm chứng | Giữ ACTIVE ở v0 (đã diễn tập rollback v0, smoke 3/3). Ở vòng tiếp theo, thử tách lesson hẹp hơn cho chunk (hoặc thêm skill riêng cho chunk) để không gây hồi quy sang normalize_name/round_money, khóa PREREG/candidate mới và kiểm chứng lại trên val theo cặp (và held-out nếu đạt gate) |
