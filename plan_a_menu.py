"""Menu đa tài khoản tiếng Việt cho Plan A, được gọi từ các file .bat thuần ASCII."""

import os
import re
import subprocess
import sys
from pathlib import Path

from multiline_ultra import configure_console

STAGES = {
    "1": "inspect",
    "2": "auto",
    "3": "initial",
    "4": "add-ultra",
    "5": "strip-base",
}


def main():
    configure_console()
    if os.name == "nt":
        os.system("title Plan A - Menu da tai khoan")
    base = Path(__file__).resolve().parent
    print("=" * 60)
    print("  Google AI Ultra 3 Bước: 30GB + Gmail -> 30GB + Ultra -> Ultra")
    print("  Chỉ mở bảng thanh toán, script KHÔNG tự bấm Đăng ký")
    print("=" * 60)
    print("\n  1. Xem Offer và gói đăng ký hiện tại (chỉ đọc)")
    print("  2. Chạy đủ 3 bước tự động (chờ bạn xác nhận từng bước)")
    print("  3. Chạy / tiếp tục từ Bước 1 (30GB + Gmail)")
    print("  4. Chạy / tiếp tục từ Bước 2 (đổi sang Ultra)")
    print("  5. Chạy / tiếp tục từ Bước 3 (bỏ 30GB chỉ giữ Ultra)")
    print("  0. Thoát\n")
    try:
        alias = input("Nhập bí danh cho tài khoản này (chữ/số/_/-): ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", alias):
            print("Bí danh không hợp lệ: chỉ dùng chữ, số, dấu gạch dưới (_) hoặc gạch ngang (-).")
            return 1
        choice = input("Chọn chức năng [0-5]: ").strip()
        if choice == "0":
            print("Đã hủy.")
            return 0
        if choice not in STAGES:
            print("Lựa chọn không hợp lệ, vui lòng nhập số từ 0 đến 5.")
            return 1
        state = Path("multiline-ultra-report") / (alias + ".json")
        print("File trạng thái: %s" % state)
        command = [
            sys.executable,
            str(base / "multiline_ultra.py"),
            "--stage", STAGES[choice],
            "--state", str(state),
        ]
        return subprocess.call(command, cwd=str(base))
    except (EOFError, KeyboardInterrupt):
        print("\nĐã hủy.")
        return 130
    finally:
        if sys.stdin.isatty():
            try:
                input("\nNhấn Enter để thoát…")
            except (EOFError, KeyboardInterrupt):
                pass


if __name__ == "__main__":
    sys.exit(main())
