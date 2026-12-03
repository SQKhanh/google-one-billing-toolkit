# Hướng dẫn sử dụng Plan A (30GB + Gmail → AI Ultra)

Tài liệu này hướng dẫn toàn bộ các file `.bat` và `.py` trong thư mục hiện tại. Các file `.bat` chỉ chứa ASCII để tránh lỗi `cmd.exe` cắt chữ Unicode; toàn bộ giao diện tiếng Việt nằm trong `plan_a_launcher.py` và `multiline_ultra.py`.

---

## 1. Danh sách file `.bat`

| File | Chức năng | Khi nào dùng |
|---|---|---|
| `00_Menu_Da_tai_khoan.bat` | Menu chọn 1–5 và hỏi bí danh tài khoản | Khi muốn thao tác trong 1 cửa sổ |
| `01_Kiem_tra_va_sua_moi_truong.bat` | Kiểm tra Python, `frida 16.x`, ADB MuMu, `su` root, CH Play, Google One, `module_910.apk`, tải `frida-server` | Lần đầu dùng, sau khi bật MuMu hoặc khi gặp lỗi |
| `02_Xem_Offer_va_Goi_hien_tai.bat` | Chỉ đọc: liệt kê Offer (`g1.30gb`, `g1.workspace_addon`, `g1.ai.pro`) và gói đang đăng ký (không mở checkout) | Kiểm tra tài khoản mới có đủ SKU hay chưa |
| `03_Chay_tron_bo_3_buoc.bat` | Chạy liền mạch Bước 1 → Bước 2 → Bước 3 (dừng chờ xác nhận ở từng bước) | Khi chạy 1 mạch từ tài khoản sạch |
| `04_Buoc_1_30GB_va_Gmail.bat` | Bước 1: mua `g1.30gb + g1.workspace_addon` | Bắt đầu trên tài khoản chưa có gói Google One |
| `05_Buoc_2_Doi_sang_Ultra.bat` | Bước 2: giữ `g1.30gb`, thay `g1.workspace_addon` sang `g1.ai.pro` (`WITHOUT_PRORATION`) | Sau khi Bước 1 đã lưu đơn thành công |
| `06_Buoc_3_Bo_30GB_chi_giu_Ultra.bat` | Bước 3: `keep=True` cho `g1.ai.pro` để gỡ `g1.30gb` | Sau khi Bước 2 đã lưu đơn thành công |
| `07_Tu_kiem_tra_offline_unittest.bat` | Chạy unit test, `py_compile` và kiểm tra `modules/module_910.apk` (không đụng giả lập) | Kiểm tra code và tính toàn vẹn file |
| `09_Mo_huong_dan_su_dung.bat` | Mở nhanh file hướng dẫn này | Khi cần xem lại cách dùng |
| `99_Don_dep_tat_Frida.bat` | Dừng tiến trình `frida-server`, xóa cache tạm (không xóa `multiline-ultra-report\*.json`) | Khi script bị tắt ngang hoặc kẹt Frida |

---

## 2. Quy trình chuẩn trên MuMu

1. Bật MuMu Player, bật **Quyền ROOT** và **ADB Debugging**, mở sẵn **CH Play** (đăng nhập **1 tài khoản Google duy nhất** để tránh Billing fallback sang nick khác; hạn chế bấm tắt tab CH Play).
2. Chạy `01_Kiem_tra_va_sua_moi_truong.bat` → thấy báo môi trường sẵn sàng.
3. Chạy `02_Xem_Offer_va_Goi_hien_tai.bat` → xác nhận tài khoản hiện đủ `g1.30gb`, `g1.workspace_addon`, `g1.ai.pro`.
4. Chạy lần lượt `04` → `05` → `06` với **cùng một bí danh** (ví dụ `acc1`). Đổi tài khoản Google mới thì đổi sang bí danh mới (ví dụ `acc2`).
5. Ở mỗi bước, tự kiểm tra giá và nội dung trên bảng thanh toán MuMu, bấm Đăng ký thủ công rồi mới quay lại cửa sổ đen nhập `y`.
6. Sau Bước 3, vào CH Play → *Thanh toán và gói đăng ký* → *Gói đăng ký* xác nhận **kỳ thanh toán kế tiếp chỉ còn giá Google AI Ultra**.

> Xem thêm chi tiết kỹ thuật và bảng xử lý lỗi tại `Google_AI_Ultra_3_buoc.md`.
