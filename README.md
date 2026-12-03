# Google One Billing Toolkit (Plan A · 3 Bước · Billing 9.1.0)

> Bộ script hỗ trợ kiểm tra và mở bảng thanh toán Google Play qua **API thay thế cấp item (`SubscriptionProductReplacementParams`)** của **Google Play Billing 9.1.0**, kèm bộ kiểm tra môi trường tự động cho Windows + MuMu Player / Android đã root.

---

## 1. Tổng quan quy trình Plan A

Script **chỉ tạo tham số Billing 9.1.0 và mở bảng thanh toán Play**, tuyệt đối không tự động xác nhận mua. Bạn tự kiểm tra giá/nội dung trên màn hình thiết bị, bấm xác nhận thủ công rồi nhập `y` để script đọc `library.db` đối chiếu và lưu `purchaseToken` theo bí danh tài khoản:

1. **Bước 1 (`initial`)**: Mua gói nền 2 sản phẩm `g1.30gb + g1.workspace_addon` *(bước này có thu phí gói nền kỳ đầu)*.
2. **Bước 2 (`add-ultra`)**: Giữ `g1.30gb` (`keep: True`) và thay `g1.workspace_addon` bằng `g1.ai.pro` với chế độ `WITHOUT_PRORATION` (`3`, kích hoạt trong chu kỳ hiện tại và dời tiền sang kỳ kế tiếp).
3. **Bước 3 (`strip-base`)**: Gửi `keep: True` (`KEEP_EXISTING`) cho `g1.ai.pro` để gỡ `g1.30gb` khỏi kỳ thanh toán kế tiếp và hoàn tất chuyển gói sang **Google AI Ultra**.

> **Lưu ý về thời hạn:** `g1.ai.pro` là gói chu kỳ `P1M` (1 tháng). Chế độ `WITHOUT_PRORATION` chỉ áp dụng cho chu kỳ đầu tiên này và dời khoản thu của Ultra sang ngày gia hạn kế tiếp (sau 1 tháng). Kiểm tra và quản lý gia hạn trực tiếp tại **Google Play → Gói đăng ký**.

---

## 2. Yêu cầu trước khi cài đặt

- **Windows 10/11** (khuyên dùng để chạy bộ `.bat`).
- **Python 3.9 – 3.13** (khuyên dùng **Python 3.12**; **không dùng Python 3.14+ hoặc `frida >= 17`** vì cần `frida==16.5.9` bản `16.x` vẫn còn Java bridge).
- **MuMu Player 12** (Android 10+, bật **Quyền ROOT** và **ADB Debugging**) hoặc thiết bị Android đã root.
- Trên thiết bị đã cài **CH Play** (`com.android.vending`) và **Google One** (`com.google.android.apps.subscriptions.red`).

---

## 3. Cài đặt môi trường & cấu hình PATH (cho máy mới)

### Bước 1: Tải mã nguồn về máy
Clone hoặc tải ZIP từ GitHub và giải nén vào một thư mục có quyền ghi (ví dụ `C:\Tools\google-one-billing-toolkit`, tránh đặt trong `C:\Program Files` hay thư mục hệ thống):

```bash
git clone https://github.com/SQKhanh/google-one-billing-toolkit.git
cd google-one-billing-toolkit
```

### Bước 2: Cài Python và thiết lập `PATH` / `.venv`
Bạn chọn **1 trong 2 cách** dưới đây:

- **Cách A — Tạo `.venv` riêng trong thư mục dự án (Khuyên dùng, không đụng Python hệ thống):**
  1. Cài **Python 3.12** từ `python.org` (khi cài **tích chọn `Add python.exe to PATH`**).
  2. Mở Terminal/CMD tại thư mục dự án, tạo `.venv` và cài đúng `frida==16.5.9`:
     ```bat
     py -3.12 -m venv .venv
     .venv\Scripts\python.exe -m pip install -r requirements.txt
     ```
  3. Toàn bộ file `.bat` qua `_common.bat` sẽ **tự động ưu tiên dùng `.venv\Scripts\python.exe`** trước mọi bản Python khác trên máy.

- **Cách B — Để script tự cài bằng `winget`:**
  - Nếu máy chưa có Python, chỉ cần nhấp đúp **`01_Kiem_tra_va_sua_moi_truong.bat`**. Script sẽ tự chạy `winget install --id Python.Python.3.12 -e` (cài xong đóng cửa sổ và mở lại `01`, script sẽ tự cài `frida==16.5.9` qua `pip`).
  - *(Nếu trên Windows gõ `python` bị mở Microsoft Store placeholder ở `WindowsApps`, hãy tắt App execution aliases của Python hoặc dùng Cách A với `.venv`)*.

### Bước 3: Cài MuMu Player & cấu hình đường dẫn `adb.exe` (`ADB_PATH` / `PATH`)
1. Cài **MuMu Player**, vào **Cài đặt thiết bị** bật **Quyền ROOT** và **Gỡ lỗi ADB (ADB Debugging)**, rồi khởi động lại MuMu.
2. **Thiết lập đường dẫn `adb.exe`:**
   - Nếu cài MuMu ở vị trí chuẩn (ví dụ `E:\Netease\MuMuPlayer\nx_main\adb.exe`, `C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe`, v.v.) hoặc đã có Android `platform-tools` trong `PATH`, `_common.bat` và `01` sẽ **tự nhận diện `adb.exe` và lưu sẵn vào `_env.local.bat`**.
   - **Nếu cài MuMu ở ổ đĩa/thư mục khác hoặc `01` báo không tìm thấy `adb.exe`**, làm theo **1 trong 2 cách**:
     - **Cách 1 (thêm vào `PATH` Windows):** Copy thư mục chứa `adb.exe` (ví dụ `D:\MuMuPlayer\nx_main` hoặc `C:\platform-tools`), mở **Start → Edit the system environment variables → Environment Variables → Path → New**, dán đường dẫn vào rồi bấm **OK**, sau đó mở lại cửa sổ CMD mới.
     - **Cách 2 (trỏ trực tiếp qua `_env.local.bat` / `ADB_PATH`):** Tạo (hoặc sửa) file `_env.local.bat` ngay trong thư mục gốc của repo:
       ```bat
       @echo off
       set "ADB_PATH=D:\DuongDanCuaBan\adb.exe"
       ```
       Hoặc chạy tạm trong CMD trước khi gọi Python CLI:
       ```bat
       set "ADB_PATH=D:\DuongDanCuaBan\adb.exe"
       ```

### Bước 4: Chạy kiểm tra & hoàn tất thiết lập thiết bị (`01`)
1. Bật **1 máy ảo MuMu duy nhất** (không mở nhiều instance cùng lúc để tránh script nối nhầm cổng ADB).
2. Cài CH Play + Google One, đăng nhập **1 tài khoản Google sạch** (chưa có gói Google One hoạt động; hồ sơ thanh toán & quốc gia Play hỗ trợ `g1.30gb` như **US** và đã gắn thẻ/phương thức thanh toán hợp lệ). Mở Google One 1 lần cho nhận tài khoản; **hạn chế bấm tắt tab CH Play trên MuMu**.
3. Nhấp đúp **`01_Kiem_tra_va_sua_moi_truong.bat`** (bấm **Yes** nếu UAC hỏi quyền Admin).
   - Script tự kiểm tra Python, cài/kiểm tra `frida 16.5.9`, lưu `_env.local.bat`, kết nối ADB MuMu (thử các cổng `5555`, `16384`, `7555`, `16416`, `62001`, `21503`), kiểm tra root (`adbd` hoặc `su`), CH Play, Google One, kiểm tra `modules/module_910.apk` và đẩy `/data/local/tmp/frida-server-16.5.9` lên thiết bị.
   - Khi thấy **`Môi trường đã sẵn sàng! Tiếp theo: chạy 02_Xem_Offer_va_Goi_hien_tai.bat`** là xong phần setup.

---

## 4. Danh sách file `.bat` & cách chạy

| File | Chức năng | Khi nào dùng |
|---|---|---|
| `01_Kiem_tra_va_sua_moi_truong.bat` | Kiểm tra & tự sửa Python, `frida 16.x`, ADB/PATH, root, CH Play, Google One, `frida-server` | Lần đầu trên máy mới hoặc khi tạo máy ảo MuMu mới |
| `02_Xem_Offer_va_Goi_hien_tai.bat` | Chỉ đọc: liệt kê Offer (`g1.30gb`, `g1.workspace_addon`, `g1.ai.pro`) và gói đang có (không mở thanh toán) | Trước mỗi nick mới để check đủ SKU & nick sạch |
| `03_Chay_tron_bo_3_buoc.bat` | Chạy liền mạch `initial` → `add-ultra` → `strip-base` trong 1 cửa sổ | Khi chạy trơn 1 nick mới từ đầu đến cuối |
| `04_Buoc_1_30GB_va_Gmail.bat` | Bước 1: mua `g1.30gb + g1.workspace_addon` | Khi muốn chạy tách từng bước |
| `05_Buoc_2_Doi_sang_Ultra.bat` | Bước 2: giữ `g1.30gb`, đổi Gmail Add On → `g1.ai.pro` (`WITHOUT_PRORATION`) | Sau khi Bước 1 đã lưu thành công |
| `06_Buoc_3_Bo_30GB_chi_giu_Ultra.bat` | Bước 3: gửi `keep=True` cho `g1.ai.pro` để gỡ `g1.30gb` | Sau khi Bước 2 đã lưu thành công |
| `00_Menu_Da_tai_khoan.bat` / `PlanA_30GB_Gmail_to_Ultra.bat` | Menu chọn chức năng `1–5` và nhập bí danh tài khoản | Khi muốn thao tác tất cả trong 1 menu |
| `07_Tu_kiem_tra_offline_unittest.bat` | Chạy unit test, `py_compile` và kiểm tra `modules/module_910.apk` | Kiểm tra code offline (không cần MuMu) |
| `99_Don_dep_tat_Frida.bat` | Dừng `frida-server` trên thiết bị, xóa cache tạm (`__pycache__`, `library-live.db`) mà vẫn giữ `multiline-ultra-report\*.json` | Khi đổi nick hoặc script bị tắt ngang / kẹt Frida |
| `09_Mo_huong_dan_su_dung.bat` | Mở nhanh tài liệu `Huong_dan_su_dung.md` | Xem lại hướng dẫn nhanh |

> Xem thêm chi tiết kỹ thuật và bảng xử lý lỗi tại [Huong_dan_su_dung.md](Huong_dan_su_dung.md) và [Google_AI_Ultra_3_buoc.md](Google_AI_Ultra_3_buoc.md).

---

## 5. Quy trình chạy nhiều tài khoản & đối chiếu sau Bước 3

- **Bí danh tài khoản:** Mỗi nick dùng 1 bí danh riêng (`acc1`, `acc2`… chỉ gồm chữ, số, `_` hoặc `-`), lưu riêng tại `multiline-ultra-report\<bí_danh>.json`. Nếu chạy lẻ `04 → 05 → 06`, cả 3 bước của cùng 1 nick phải nhập **đúng 1 bí danh**.
- **Khi chuyển sang nick mới:**
  1. Chạy `99_Don_dep_tat_Frida.bat`.
  2. Trên MuMu vào **Settings → Accounts → Google → Remove account** gỡ nick cũ ra (gỡ trên máy ảo **không** làm mất gói đã kích hoạt), giữ đúng **1 nick mới duy nhất** trên máy rồi mở app Google One 1 lần.
  3. Chạy `02` xác nhận lên đủ Offer và `Không thấy gói đăng ký đang hoạt động.`, rồi chạy `03` (hoặc `04 → 05 → 06`) với bí danh mới (`acc2`, `acc3`…).
- **3 điểm phải đối chiếu sau Bước 3:**
  1. Trang chủ **Google One**: hiện **Google AI Ultra** và nút **Quản lý / Manage**.
  2. Trang quyền lợi / Storage Google One: dung lượng **30 TB**.
  3. **CH Play → Thanh toán và gói đăng ký → Gói đăng ký**: chỉ còn đơn giá **Google AI Ultra** cho kỳ thanh toán kế tiếp (nếu không gia hạn tháng sau thì kiểm tra xong hết mới bấm **Cancel subscription**).

---

## 6. Chạy qua CLI & kiểm tra offline

```bash
python multiline_ultra.py --stage inspect
python multiline_ultra.py --stage auto       --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage initial    --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage add-ultra  --state multiline-ultra-report/acc1.json
python multiline_ultra.py --stage strip-base --state multiline-ultra-report/acc1.json
```

Kiểm tra offline toàn bộ mã nguồn & module APK:

```bash
python -m unittest discover -s tests -v
python -m py_compile multiline_ultra.py plan_a_device.py plan_a_envcheck.py plan_a_launcher.py plan_a_menu.py
python -m zipfile -t modules/module_910.apk
```
