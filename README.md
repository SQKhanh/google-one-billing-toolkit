# Google AI Pro Free Trial Stack (`google-one-billing-toolkit`)

> Bộ script quét tất cả gói dùng thử miễn phí **Google AI Pro (2 TB / 5 TB / 30 TB)** còn khả dụng trên tài khoản Google, sắp xếp từ ngắn đến dài rồi nạp toàn bộ vào **1 bảng thanh toán Google Play duy nhất (`US$0.00` hôm nay)**.

Script **chỉ mở bảng thanh toán Play (`launchBillingFlow`), tuyệt đối không tự bấm Đăng ký**. Bạn kiểm tra đúng tổng tiền `$0.00` hôm nay rồi bấm xác nhận thủ công trên thiết bị.

---

## 1. Nguyên lý hoạt động

- Play `BillingFlowParams.setProductDetailsParamsList()` cho phép truyền nhiều `ProductDetailsParams` cùng lúc trong 1 phiên thanh toán.
- Offer dùng thử có **2 chu kỳ (`phases`)**: `phases[0]` có `micros == 0` (giai đoạn dùng thử `$0.00` hôm nay) và `phases[1]` là giá gia hạn sau khi hết hạn thử.
- [pro_trials.py](pro_trials.py) chỉ lọc các offer có `phases[0].micros == 0`, sắp xếp theo thời hạn tăng dần và mở bảng thanh toán chung.
- Các gói kích hoạt **song song**: thời hạn dùng kéo dài tới mốc của **gói dài nhất** *(không cộng dồn các gói lại thành 1 mốc)*, và mỗi gói giữ ngày gia hạn độc lập trên Play.

---

## 2. Yêu cầu môi trường

- **Windows 10/11**.
- **Python 3.9 – 3.13** (khuyên dùng **Python 3.12**, cần `frida==16.5.9` nhánh `16.x` vẫn còn Java bridge).
- **MuMu Player 12** (Android 10+, bật **Quyền ROOT** và **ADB Debugging**) hoặc thiết bị Android đã root.
- Đã cài **CH Play** (`com.android.vending`) và **Google One** (`com.google.android.apps.subscriptions.red`).

---

## 3. Cài đặt môi trường & PATH (cho máy mới)

### Bước 1: Clone repository
```bash
git clone https://github.com/SQKhanh/google-one-billing-toolkit.git
cd google-one-billing-toolkit
```

### Bước 2: Cài Python & thiết lập `.venv` / `PATH`
- **Cách A — Tạo `.venv` riêng (Khuyên dùng):**
  1. Cài **Python 3.12** từ `python.org` (**tích `Add python.exe to PATH`**).
  2. Chạy lệnh tạo `.venv` và cài `frida==16.5.9`:
     ```bat
     py -3.12 -m venv .venv
     .venv\Scripts\python.exe -m pip install -r requirements.txt
     ```
  3. Toàn bộ file `.bat` qua `_common.bat` tự ưu tiên dùng `.venv\Scripts\python.exe`.
- **Cách B — Để file `00` tự cài bằng `winget`:**
  - Nếu máy chưa có Python, nhấp đúp **`00_Kiem_tra_va_sua_moi_truong.bat`** — script tự gọi `winget install Python.Python.3.12` (cài xong mở lại `00` để cài `frida`).

### Bước 3: Thiết lập `adb.exe` (`PATH` / `ADB_PATH` / `_env.local.bat`)
- Nếu cài MuMu ở vị trí chuẩn (`E:\Netease\MuMuPlayer\nx_main\adb.exe`, `C:\Program Files\Netease\...`) hoặc đã có `platform-tools` trong `PATH`, script tự nhận diện và lưu vào `_env.local.bat`.
- Nếu cài MuMu ở ổ đĩa khác: thêm thư mục chứa `adb.exe` vào **Windows Environment Variables → Path**, hoặc tạo file `_env.local.bat` cạnh script:
  ```bat
  @echo off
  set "ADB_PATH=D:\DuongDanCuaBan\adb.exe"
  ```

### Bước 4: Kiểm tra môi trường & đẩy `frida-server` (`00`)
1. Bật thiết bị / MuMu (bật **ROOT** + **ADB Debugging**), cài CH Play + Google One, đăng nhập **1 tài khoản Google sạch** chưa có gói Google One hoạt động và gắn thanh toán khớp vùng; mở CH Play và Google One 1 lần *(hạn chế tắt ngang tab CH Play trên MuMu)*.
2. Nhấp đúp **`00_Kiem_tra_va_sua_moi_truong.bat`** (bấm **Yes** UAC) để kiểm tra Python, `frida 16.5.9`, ADB, root (`adbd`/`su`), `module_910.apk` và đẩy `/data/local/tmp/frida-server-16.5.9`.

---

## 4. Danh sách file `.bat` & cách chạy từng bước

| File | Chức năng |
|---|---|
| `00_Kiem_tra_va_sua_moi_truong.bat` | Kiểm tra & tự sửa Python, `frida 16.5.9`, ADB/PATH, root, CH Play, Google One, `frida-server` |
| `01_Quet_goi_thu_Pro.bat` | **Chỉ đọc:** quét các SKU dùng thử `$0.00` khả dụng + kiểm tra tài khoản có gói Google One nào chưa (không mở checkout) |
| `02_Ghep_tat_ca_goi_thu_Pro.bat` | Quét và mở **1 bảng thanh toán Play** chứa toàn bộ gói dùng thử `$0.00` đã sắp xếp |
| `07_Tu_kiem_tra_offline_unittest.bat` | Chạy unit test, `py_compile` và kiểm tra tính toàn vẹn `modules/module_910.apk` |
| `99_Don_dep_tat_Frida.bat` | Dừng `frida-server` trên thiết bị và xóa cache tạm |

### Thao tác khi mở `01` và `02`:
1. Mặc định toolkit **chỉ tìm MuMu / giả lập** và tự bỏ qua điện thoại thật cắm USB (cũng tự gộp các cổng ADB trùng của cùng 1 máy ảo MuMu; nếu muốn dùng điện thoại thật qua USB hãy truyền thêm `--allow-usb` hoặc chỉ định thẳng `--serial <SERIAL>`).
2. Chạy **`01_Quet_goi_thu_Pro.bat`** trước để xem nick hiện tại đang có những gói dùng thử `$0` nào và đảm bảo báo `Khong co goi Google One dang hoat dong`.
   - Khi chỉ có **1 máy ảo đã ROOT**: bấm **`Enter`** luôn ở dòng `Chon thiet bi:` để script tự chọn (`--auto-one-rooted`).
   - Khi có **nhiều giả lập online**: script liệt kê danh sách đánh số `[1..N]` và yêu cầu nhập đúng số thứ tự hoặc serial (vd `1` hoặc `127.0.0.1:16416`) để tránh thao tác nhầm tài khoản.
3. Chạy **`02_Ghep_tat_ca_goi_thu_Pro.bat`** và nhập số/serial hoặc bấm `Enter` chọn thiết bị.
4. Trên màn hình thiết bị khi bảng thanh toán mở ra:
   - Kiểm tra tiêu đề **`Google AI Pro (5 TB) + N gói khác`** (*"và N gói khác"* là hiển thị thu gọn của Play, tất cả gói đều đã nằm trong đơn) và số tiền **hôm nay PHẢI là `US$0.00`** (hoặc `0đ`).
   - Bấm **Subscribe / Đăng ký** lần 1 → hiện màn xác nhận cuối → bấm **Subscribe / Đăng ký** lần 2.
   - Giữ mạng/VPN ổn định trong **~15 giây** lúc Play hiển thị *Processing / Đang xử lý* cho đến khi hoàn tất.
5. Kiểm tra **Google One** (nếu vẫn hiện `15 GB`, đóng app hoặc xóa cache Google One rồi mở lại) và vào **CH Play → Gói đăng ký** quản lý/hủy gia hạn từng gói con trước ngày đến hạn.

---

## 5. Danh sách SKU ứng viên & CLI

Các SKU được quét tự động:
`g1.2tb.ai.18months_eft`, `15months_eft`, `12months_eft`, `9months_eft`, `6months_eft`, `4months_eft`, `3months_eft`, `2months_eft`, `1month_eft`, `g1.2tb.ai.subs_variant`, `g1.5tb.ai.12months_eft`, `g1.5tb.ai.6months_eft`, `g1.30tb.ai.12months_eft`, `g1.play.2tb.ai`, `g1.play.2tb.ai.student`, `g1.play.ai`, `g1.ai.2tb.12months_eft`, `g1.ai.5tb.12months_eft`, `g1.gemini.2tb.12months_eft`.

Chạy bằng CLI:

```bash
python pro_trials.py --list-devices
python pro_trials.py --scan --auto-one-rooted
python pro_trials.py --scan --serial 127.0.0.1:16416
python pro_trials.py --serial 127.0.0.1:16416
python pro_trials.py --allow-usb --list-devices
python pro_trials.py --skus g1.2tb.ai.12months_eft,g1.2tb.ai.6months_eft --scan
python pro_trials.py --cleanup
```

Kiểm tra offline:

```bash
python -m unittest discover -s tests -v
python -m py_compile adb_device.py billing_bridge.py env_check.py pro_trials.py
python -m zipfile -t modules/module_910.apk
```
