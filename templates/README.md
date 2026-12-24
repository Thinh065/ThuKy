# Mẫu văn bản đầu ra (`templates/`)

Thư mục này quản lý quy chuẩn mẫu xuất văn bản văn phòng Việt Nam cho `ThưKý`.

## Định dạng đã hỗ trợ trực tiếp qua API (`apps/api/src/thuky_api/exporter.py`)
1. **Word `.docx` (`GET /api/documents/{doc_id}/export/docx`):**
   - Hóa đơn GTGT → *Phiếu đề nghị thanh toán & Bảng kê hóa đơn* (chuẩn Quốc hiệu, Tiêu ngữ, khổ A4 Nghị định 30/2020/NĐ-CP, bảng hàng hóa có viền, tổng cộng & số tiền bằng chữ).
   - Hợp đồng → *Phiếu tóm tắt & Rà soát hợp đồng* (Bên A/B, MST, CCCD đại diện, điều khoản giá trị, thời hạn, mức phạt vi phạm).
2. **Excel `.csv` UTF-8 BOM (`GET /api/documents/{doc_id}/export/csv`):**
   - Xuất thẳng bảng dòng hàng hóa (`LineItem`) hoặc tóm tắt hợp đồng mở bằng Microsoft Excel không bị vỡ dấu tiếng Việt.
3. **JSON (`GET /api/documents/{doc_id}/export/json?masked=true|false`):**
   - Xuất bản gốc cho kế toán/ERP nội bộ, hoặc đặt `masked=true` để xuất bản đã che PII (`[TEN_1]`, `[CCCD_1]`) an toàn gửi công cụ ngoài.

## Mở rộng mẫu `.docx` riêng của công ty
Khi doanh nghiệp có sẵn file `.docx` nhận diện thương hiệu (logo, header/footer riêng), đặt file vào thư mục này và dùng `docxtpl` (`python-docx-template`) với đúng khóa JSON của [schemas.py](../eval/thuky_eval/schemas.py) (`{{ seller.company }}`, `{{ total }}`, `{% for item in items %}`).
