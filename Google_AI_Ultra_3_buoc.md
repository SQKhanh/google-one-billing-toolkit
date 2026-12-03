# Quy trình Google One 3 bước (Plan A · Billing 9.1.0)

> Tài liệu tham khảo kỹ thuật dựa trên thực nghiệm ngày 2026-12-04. Chính sách phía Google Play có thể thay đổi bất cứ lúc nào.

---

## 1. Nguyên lý cốt lõi

Gói đăng ký nhiều sản phẩm của Play (`gói nền + tiện ích bổ sung`) có đặc điểm:
- Hạng gói được quyết định theo **mục nền**, còn API nâng cấp cấp từng item (`SubscriptionProductReplacementParams`) của **Billing 9.1.0** cho phép giữ/thay từng item với chế độ `WITHOUT_PRORATION` (mode `3`: không tính tiền ngay khi đổi mà dời thanh toán sang chu kỳ kế tiếp).

---

## 2. Điều kiện trước khi chạy

| Hạng mục | Yêu cầu |
|---|---|
| Thiết bị | Android 10+ đã root (`adbd` hoặc `su`), cài CH Play + Google One |
| Tài khoản | Chưa có gói Google One đang hoạt động (tài khoản sạch) |
| Quốc gia Play | Hỗ trợ đủ 3 SKU: `g1.30gb`, `g1.workspace_addon`, `g1.ai.pro` (ví dụ JP / US) |
| Thanh toán | Đã gắn thẻ / phương thức thanh toán hợp lệ khớp quốc gia tài khoản |
| Thư viện | `modules/module_910.apk` (Billing 9.1.0 có `SubscriptionProductReplacementParams`) |

---

## 3. Chi tiết 3 bước

### Bước 1 (`initial`): Tạo gói 2 item
- Gửi `g1.30gb` (`keep: false`) + `g1.workspace_addon` (`keep: false`).
- **Bước này có trừ tiền thật** của gói 30GB/Gmail theo bảng thanh toán (ví dụ ở JP là `JP¥420/tháng`).
- Kết quả đơn: `["g1.30gb", "g1.workspace_addon"]`.

### Bước 2 (`add-ultra`): Giữ 30GB, đổi Gmail Add On → Ultra
- Gửi `g1.30gb` (`keep: true`) + `g1.ai.pro` (`replaceFrom: "g1.workspace_addon"`, `replacementMode: 3`).
- Bảng thanh toán phải hiện thông báo sắp gỡ `"Gmail Professional Add On"`, tổng hôm nay `0`.
- Kết quả đơn: `["g1.30gb", "g1.ai.pro"]`.

### Bước 3 (`strip-base`): Gỡ 30GB, chỉ giữ lại AI Ultra
- Gửi `g1.ai.pro` với `keep: true` (`KEEP_EXISTING`, không gửi `keep: false` để tránh lỗi *"Bạn đã sở hữu gói này"*).
- Bảng thanh toán phải hiện thông báo sắp gỡ `"30 GB"`, hôm nay `0`, kỳ tiếp theo chỉ còn giá AI Ultra.
- Kết quả cuối: `["g1.ai.pro"]`.

---

## 4. Ba điểm bắt buộc phải đối chiếu sau Bước 3

1. Trang chủ **Google One** → *Gói hiện tại*: hiển thị **Google AI Ultra**, nút là **Quản lý** (không phải Nâng cấp).
2. Trang quyền lợi Google One: dung lượng **30 TB**.
3. Trang **Gói đăng ký CH Play**: lần thanh toán kế tiếp chỉ còn tiền của **Google AI Ultra** (không còn cộng thêm tiền `30 GB`).

---

## 5. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Bước 3 báo *"Bạn đã sở hữu nội dung này"* | Gửi `keep: false` mua mới Ultra | Phải giữ `keep: true` (đã sửa trong code + test) |
| `responseCode 5` | Sai tham số (gói 1 item nhưng dùng API thay item) | Quay lại đúng trạng thái 2 item rồi mới chạy bước thay |
| `responseCode 6` | Gói đang ở trạng thái đã hủy (`autoRenewing = false`) | Bật gia hạn lại trước khi nâng cấp |
| Lệch trạng thái / thiếu token | Nhập nhầm bí danh giữa 2 bước | Dùng đúng 1 bí danh cho cả 3 bước của 1 nick |
| Bảng thanh toán tự đóng / kẹt tải | Mất kết nối mạng hoặc proxy VPN chặn | Kiểm tra mạng, chạy `99_Don_dep_tat_Frida.bat` rồi thử lại |
| Kiểm tra trực tiếp trong DB | Muốn xem dữ liệu gốc `library.db` | Xem bảng `ownership` (`doc_id like 'subs:%'`), mảng `productIds` |
