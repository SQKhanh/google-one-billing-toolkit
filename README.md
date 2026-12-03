# Google AI Ultra 3-Step Billing Flow (Billing 9.1.0 · Plan A)

> Tài liệu kỹ thuật và bộ script tự động hóa mở bảng thanh toán Google Play qua 3 giai đoạn bằng API thay thế cấp item (`SubscriptionProductReplacementParams`) của **Google Play Billing 9.1.0**.

---

## 1. Tổng quan quy trình 3 bước

Script **chỉ khởi tạo tham số Billing 9.1.0 và mở bảng thanh toán Play**, tuyệt đối không tự động xác nhận đăng ký. Người dùng kiểm tra thông tin trực tiếp trên thiết bị, bấm xác nhận thủ công rồi nhập `y` để script đọc `library.db` đối chiếu và lưu `purchaseToken` theo từng bí danh tài khoản:

1. **Bước 1 (`initial`)**: Tạo gói đăng ký nhiều sản phẩm gồm `g1.30gb + g1.workspace_addon` *(có thu phí gói nền kỳ đầu)*.
2. **Bước 2 (`add-ultra`)**: Giữ `g1.30gb` (`keep: True`) và thay `g1.workspace_addon` bằng `g1.ai.pro` với chế độ `WITHOUT_PRORATION` (`3`, chuyển khoản thu sang chu kỳ kế tiếp).
3. **Bước 3 (`strip-base`)**: Gửi `keep: True` (`KEEP_EXISTING`) cho `g1.ai.pro` để gỡ mục `g1.30gb` khỏi kỳ kế tiếp và hoàn tất chuyển gói sang **Google AI Ultra**.

> **Lưu ý về chu kỳ:** Gói `g1.ai.pro` có chu kỳ `P1M` (1 tháng). Chế độ `WITHOUT_PRORATION` kích hoạt ngay gói nâng cấp trong chu kỳ hiện tại và dời khoản thanh toán của Ultra sang kỳ gia hạn kế tiếp (sau 1 tháng). Kiểm tra và quản lý gia hạn trực tiếp trong **Google Play → Gói đăng ký**.

---

## 2. Yêu cầu môi trường

- **Hệ điều hành:** Windows (khuyên dùng) hoặc môi trường có Python 3.9–3.13 + ADB.
- **Python & Frida:** Python 3.12 + `frida==16.5.9` (script `.bat` ưu tiên dùng `.venv\Scripts\python.exe` nếu đã tạo sẵn).
- **Thiết bị Android / MuMu Player:**
  - Đã bật **Quyền ROOT** (`adbd root` hoặc `su`) và **ADB Debugging**.
  - Đã cài **CH Play** (`com.android.vending`) và **Google One** (`com.google.android.apps.subscriptions.red`).
  - Đăng nhập **1 tài khoản Google duy nhất** trên thiết bị tại thời điểm chạy để tránh lệch tài khoản giữa CH Play và `library.db` *(không tắt ngang tiến trình CH Play trên MuMu)*.
  - Hồ sơ thanh toán Play & quốc gia tài khoản khớp khu vực có hỗ trợ `g1.30gb` (ví dụ US) và chưa có gói Google One đang hoạt động.

Cài đặt thư viện Python:

```bash
python -m pip install -r requirements.txt
```

---

## 3. Danh sách file `.bat`

| File | Chức năng |
|---|---|
| `00_Menu_Da_tai_khoan.bat` / `PlanA_30GB_Gmail_to_Ultra.bat` | Menu chọn chức năng `1–5` và nhập bí danh tài khoản |
| `01_Kiem_tra_va_sua_moi_truong.bat` | Kiểm tra & tự cấu hình Python, `frida 16.x`, ADB MuMu, `su`, CH Play, Google One, `module_910.apk` và đẩy `frida-server` |
| `02_Xem_Offer_va_Goi_hien_tai.bat` | Chỉ đọc: liệt kê Offer (`g1.30gb`, `g1.workspace_addon`, `g1.ai.pro`) và gói đang hoạt động |
| `03_Chay_tron_bo_3_buoc.bat` | Chạy nối tiếp `initial` → `add-ultra` → `strip-base` trong 1 cửa sổ (dừng chờ xác nhận ở từng bước) |
| `04_Buoc_1_30GB_va_Gmail.bat` | Chạy riêng Bước 1 (`initial`) |
| `05_Buoc_2_Doi_sang_Ultra.bat` | Chạy riêng Bước 2 (`add-ultra`) |
| `06_Buoc_3_Bo_30GB_chi_giu_Ultra.bat` | Chạy riêng Bước 3 (`strip-base`) |
| `07_Tu_kiem_tra_offline_unittest.bat` | Chạy unit test, `py_compile` và kiểm tra tính toàn vẹn `modules/module_910.apk` |
| `09_Mo_huong_dan_su_dung.bat` | Mở file `Huong_dan_su_dung.md` |
| `99_Don_dep_tat_Frida.bat` | Dừng `frida-server` trên thiết bị, xóa cache tạm (`__pycache__`, `library-live.db`) mà vẫn giữ nguyên `multiline-ultra-report\*.json` |

Xem thêm hướng dẫn từng bước và xử lý lỗi tại [Huong_dan_su_dung.md](Huong_dan_su_dung.md) và [Google_AI_Ultra_3_buoc.md](Google_AI_Ultra_3_buoc.md).

---

## 4. Cách sử dụng nhanh

1. Bật MuMu (chỉ mở 1 máy ảo tại một thời điểm), bật Root + ADB Debugging, mở sẵn CH Play và đăng nhập 1 tài khoản sạch.
2. Chạy `01_Kiem_tra_va_sua_moi_truong.bat` → xác nhận môi trường đạt hết.
3. Chạy `02_Xem_Offer_va_Goi_hien_tai.bat` → xác nhận đủ 3 SKU và tài khoản chưa có gói đăng ký nào.
4. Chạy `03_Chay_tron_bo_3_buoc.bat` (hoặc chạy lần lượt `04` → `05` → `06` với **cùng một bí danh**, ví dụ `acc1`). Khi đổi sang tài khoản mới, gỡ tài khoản cũ khỏi **Settings → Accounts**, đăng nhập tài khoản mới và dùng bí danh mới (`acc2`, `acc3`…).
5. Sau Bước 3, đối chiếu 3 điểm:
   - Trang chủ app **Google One** hiển thị **Google AI Ultra** và nút **Quản lý / Manage**.
   - Trang quyền lợi Google One hiển thị dung lượng **30 TB**.
   - **CH Play → Gói đăng ký** chỉ còn đơn giá **Google AI Ultra** cho kỳ thanh toán kế tiếp.

Hoặc chạy trực tiếp bằng CLI:

```bash
python multiline_ultra.py --stage inspect
python multiline_ultra.py --stage auto       --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage initial    --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage add-ultra  --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage strip-base --state multiline-ultra-report/acc1.json
```

---

## 5. Kiểm tra offline

```bash
python -m unittest discover -s tests -v
python -m py_compile multiline_ultra.py plan_a_device.py plan_a_envcheck.py plan_a_launcher.py plan_a_menu.py
python -m zipfile -t modules/module_910.apk
```
