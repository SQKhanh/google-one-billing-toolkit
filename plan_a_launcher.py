#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Giao diện tiếng Việt cho Plan A (Google AI Ultra 3 bước).

Các file .bat chỉ giữ thuần ASCII (xin quyền Admin nếu cần, gọi file này, rồi pause)
để tránh lỗi cmd cắt chuỗi UTF-8. Toàn bộ hướng dẫn tiếng Việt nằm trong file này.

Cách dùng:
  python plan_a_launcher.py --stage menu
  python plan_a_launcher.py --stage envcheck
  python plan_a_launcher.py --stage inspect | auto | initial | add-ultra | strip-base
  python plan_a_launcher.py --stage selftest
  python plan_a_launcher.py --stage cleanup
  python plan_a_launcher.py --stage docs
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORT = BASE / "multiline-ultra-report"
MAIN = BASE / "multiline_ultra.py"
MENU = BASE / "plan_a_menu.py"
ENVCHECK = BASE / "plan_a_envcheck.py"
MODULE_APK = BASE / "modules" / "module_910.apk"
GUIDE = BASE / "Huong_dan_su_dung.md"

ALIAS_RULE = r"[A-Za-z0-9_-]+"
DEFAULT_ALIAS = "acc1"


def console():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def rule(char="=", width=64):
    print(char * width)


def banner(title, lines=()):
    rule()
    print("  " + title)
    if lines:
        rule("-", 64)
        for line in lines:
            print("  " + line)
    rule()


def existing_states():
    if not REPORT.is_dir():
        return []
    return sorted(path.name for path in REPORT.glob("*.json"))


def run_py(args):
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except (AttributeError, ValueError):
        pass
    rc = subprocess.call([sys.executable] + [str(item) for item in args], cwd=str(BASE))
    try:
        sys.stdout.flush()
    except (AttributeError, ValueError):
        pass
    return rc


def ask_alias(require_existing=False):
    """Bí danh = tên ngắn do bạn đặt để tách file trạng thái giữa các nick Google."""
    print("  Bí danh là gì: tên ngắn bạn tự đặt để phân biệt file trạng thái giữa các nick.")
    print("    Ví dụ: acc1, acc2, nick-jp — chỉ dùng chữ cái, số, dấu _ hoặc -.")
    print("    Chạy tiếp các bước 2, 3 cho cùng 1 nick phải dùng ĐÚNG bí danh bước 1.")
    print("    Bấm Enter luôn = dùng mặc định '%s'." % DEFAULT_ALIAS)
    names = existing_states()
    if names:
        print("  Các file trạng thái đang có: %s" % ", ".join(names))
    else:
        print("  Chưa có file trạng thái nào trong multiline-ultra-report/.")
    print()

    for _ in range(3):
        try:
            answer = input("Nhập bí danh: ").strip()
        except EOFError:
            answer = ""
        if not answer:
            answer = DEFAULT_ALIAS
            print("  (Enter -> dùng mặc định %s)" % answer)
        if re.fullmatch(ALIAS_RULE, answer):
            state = REPORT / (answer + ".json")
            if require_existing and not state.is_file():
                print("  [X] Không tìm thấy %s — bí danh này chưa chạy bước trước hoặc gõ nhầm." % state.name)
                print("      Hãy chạy bước trước đó hoặc nhập lại đúng bí danh đã dùng.")
                return ""
            return answer
        print("  [!] Bí danh chỉ được chứa chữ, số, _ hoặc - (không để trống), vui lòng nhập lại.")
    print("  [X] Nhập sai quá số lần, đã thoát.")
    return ""


def stage_envcheck():
    banner("01 Kiểm tra & Sửa lỗi Môi trường", [
        "Kiểm tra Python / frida 16.x / adb / MuMu / ROOT / CH Play / Google One / Module 9.1.0",
        "Tự sửa khi thiếu: frida 16.x, ADB_PATH, tải trước frida-server, tạo thư mục trạng thái",
    ])
    rc = run_py([ENVCHECK, "--fix", "--prefetch-frida-server"])
    print()
    if rc == 0:
        print("  [OK] Môi trường sẵn sàng! Tiếp theo chạy 02_Xem_Offer_va_Goi_hien_tai.bat.")
    else:
        print("  [!] Còn mục chưa đạt [X], hãy xử lý theo hướng dẫn ở trên rồi chạy lại 01.")
    return rc


def stage_selftest():
    banner("07 Tự kiểm tra Offline (không đụng giả lập)", [
        "Unit test + kiểm tra cú pháp Python + kiểm tra file APK Billing 9.1.0",
        "Nên chạy trước khi đổi máy hoặc sau khi chỉnh sửa code",
    ])
    print("[1/3] Chạy unit test")
    rc = run_py(["-m", "unittest", "discover", "-s", "tests", "-v"])
    if rc != 0:
        print("\n  [X] Unit test thất bại.")
        return rc

    print("\n[2/3] Kiểm tra cú pháp Python")
    rc = run_py(["-m", "py_compile", "multiline_ultra.py", "plan_a_device.py",
                 "plan_a_menu.py", "plan_a_envcheck.py", "plan_a_launcher.py"])
    if rc != 0:
        print("\n  [X] Lỗi cú pháp Python, xem tên file và dòng lỗi ở trên.")
        return rc
    print("      [OK] Cả 5 file Python biên dịch sạch")

    print("\n[3/3] Kiểm tra file modules/module_910.apk")
    if not MODULE_APK.is_file():
        print("  [X] Thiếu %s" % MODULE_APK)
        return 1
    try:
        with zipfile.ZipFile(MODULE_APK) as archive:
            broken = archive.testzip()
    except Exception as exc:  # noqa: BLE001
        print("  [X] APK lỗi không giải nén được: %s" % exc)
        return 1
    if broken:
        print("  [X] File bên trong APK bị hỏng: %s" % broken)
        return 1
    print("      [OK] modules/module_910.apk nguyên vẹn (%d bytes)" % MODULE_APK.stat().st_size)

    print()
    print("  [OK] Kiểm tra offline đạt hết! Để kiểm tra thiết bị MuMu, chạy 01_Kiem_tra_va_sua_moi_truong.bat.")
    return 0


def stage_cleanup():
    banner("99 Dọn dẹp & Dừng Frida", [
        "Dừng frida-server trên thiết bị, xóa library.db tạm và __pycache__",
        "KHÔNG xóa file trạng thái (multiline-ultra-report\\*.json được giữ nguyên)",
        "Dùng khi: script bị tắt ngang, lỗi kẹt frida-server, hoặc muốn làm sạch phiên chạy",
    ])
    import plan_a_device as dev

    adb = dev.find_adb()
    if adb:
        dev.ADB = adb
        dev.SERIAL = None
        out = dev.sh("devices", timeout=30)
        serials = [
            line.split()[0]
            for line in out.splitlines()[1:]
            if len(line.split()) >= 2 and line.split()[1] == "device"
        ]
        if not serials:
            print("  [!] Chưa có thiết bị online, bỏ qua bước dọn trên thiết bị.")
        for serial in serials:
            dev.SERIAL = serial
            print("  Thiết bị: %s" % serial)
            dev.kill_frida_processes()
            try:
                dev.root_sh("rm -f /data/local/tmp/plan_a_library_live.db", timeout=30)
            except Exception:
                pass
            print("      [OK] Đã dừng tiến trình frida và xóa library.db tạm")
    else:
        print("  [!] Không tìm thấy adb, chỉ dọn cache trên máy tính.")

    print()
    print("  Dọn cache trên máy tính:")
    for path in (BASE / "__pycache__", BASE / "tests" / "__pycache__"):
        shutil.rmtree(path, ignore_errors=True)
    for name in ("library-live.db",):
        target = REPORT / name
        if target.exists():
            target.unlink()
    print("      [OK] Đã xóa __pycache__ và library-live.db tạm (giữ nguyên .runtime)")
    print()
    names = existing_states()
    print("  File trạng thái còn giữ lại: %s" % (", ".join(names) if names else "(trống)"))
    print()
    print("  [OK] Dọn dẹp xong.")
    return 0


def stage_docs():
    if not GUIDE.is_file():
        print("  [X] Không tìm thấy Huong_dan_su_dung.md trong thư mục hiện tại.")
        return 1
    try:
        os.startfile(str(GUIDE))  # type: ignore[attr-defined]
    except Exception as exc:  # noqa: BLE001
        print("  [!] Không tự mở được (%s), bạn mở tay file này nhé: %s" % (exc, GUIDE))
        return 1
    print("  Đã mở Huong_dan_su_dung.md")
    return 0


def stage_menu():
    banner("Menu chính Plan A", [
        "30GB + Gmail -> 30GB + AI Ultra -> AI Ultra",
        "Chỉ mở bảng thanh toán Google Play, không tự bấm Đăng ký",
    ])
    return run_py([MENU])


def stage_inspect():
    banner("02 Kiểm tra chỉ đọc: Offer & Gói hiện tại", [
        "Không mua, không mở bảng thanh toán",
        "Liệt kê được Offer nghĩa là ADB, ROOT, Frida và module Billing 9.1.0 đã thông suốt",
    ])
    rc = run_py([MAIN, "--stage", "inspect", "--state", REPORT / "_inspect.json"])
    print()
    if rc == 0:
        print("  [OK] Truy vấn xong! Muốn chạy nick mới từ đầu: dùng 04 -> 05 -> 06 (hoặc 03).")
    else:
        print("  [!] Truy vấn thất bại. Kiểm tra lại:")
        print("      - Đã mở MuMu, cài Google One và đăng nhập tài khoản Google chưa")
        print("      - Đã bật ROOT trong MuMu và không tắt ngang CH Play chưa")
        print("      - CH Play bản mới đã hỗ trợ Billing 9.1.0 chưa")
        print("      Chạy 01_Kiem_tra_va_sua_moi_truong.bat để xem chi tiết.")
    return rc


STAGE_TEXT = {
    "initial": {
        "title": "04 Bước 1: Mua gói nền 30GB + Gmail Add On",
        "lines": [
            "Đơn gửi lên Play: g1.30gb + g1.workspace_addon",
            "Kiểm tra kỹ: giá hôm nay (bước này có trừ tiền thật), ưu đãi và tổng kỳ sau",
            "Bấm Đăng ký trên MuMu xong, quay lại đây gõ y để lưu purchaseToken",
            "Chỉ dùng cho tài khoản sạch chưa có gói Google One đang hoạt động",
        ],
        "prompt": "Nhập bí danh cho tài khoản này (ví dụ acc1):",
    },
    "add-ultra": {
        "title": "05 Bước 2: Giữ 30GB, đổi Gmail Add On sang AI Ultra",
        "lines": [
            "Đơn gửi lên Play: giữ g1.30gb + thay g1.workspace_addon bằng g1.ai.pro",
            "Chế độ: WITHOUT_PRORATION (thay thế cấp item, chuyển tiền sang kỳ sau)",
            "Kiểm tra kỹ: 30GB còn nguyên, báo gỡ Gmail Add On, hôm nay 0đ, ngày thu đầu tiên",
            "Điều kiện: cùng bí danh này đã chạy xong Bước 1 (có token 30GB+Gmail)",
        ],
        "prompt": "Nhập đúng bí danh đã dùng ở Bước 1:",
    },
    "strip-base": {
        "title": "06 Bước 3: Gỡ 30GB, chỉ giữ lại AI Ultra",
        "lines": [
            "Đơn gửi lên Play: keep=True cho g1.ai.pro (gỡ bỏ g1.30gb khỏi gói)",
            "Kiểm tra kỹ: báo sắp gỡ '30 GB', hôm nay 0đ, kỳ sau chỉ còn giá AI Ultra",
            "Xong nhớ vào Play -> Gói đăng ký kiểm tra số tiền kỳ tới chỉ còn Ultra",
            "Điều kiện: cùng bí danh này đã chạy xong Bước 2 (đang giữ 30GB+Ultra)",
        ],
        "prompt": "Nhập đúng bí danh đã dùng ở Bước 2:",
    },
    "auto": {
        "title": "03 Chạy trọn bộ 3 bước: 30GB+Gmail -> 30GB+Ultra -> Ultra",
        "lines": [
            "Chạy tuần tự: initial -> add-ultra -> strip-base",
            "Mỗi bước đều mở bảng thanh toán và dừng chờ bạn tự xác nhận rồi bấm y",
            "Điều kiện: tài khoản sạch chưa có gói Google One nào đang hoạt động",
        ],
        "prompt": "Nhập bí danh cho tài khoản này (ví dụ acc1):",
    },
}


def run_stage(stage):
    text = STAGE_TEXT[stage]
    banner(text["title"], text["lines"])
    print()
    print(text["prompt"])

    need_exist = stage in ("add-ultra", "strip-base")
    alias = ask_alias(require_existing=need_exist)
    if not alias:
        return 1
    state = REPORT / (alias + ".json")
    if stage == "initial" and state.is_file():
        print("  [!] Bí danh này đã có file trạng thái (%s); chạy lại Bước 1 sẽ ghi đè token mới." % state.name)
    print("  File trạng thái: multiline-ultra-report\\%s.json" % alias)
    print()

    rc = run_py([MAIN, "--stage", stage, "--state", state])
    print()
    if rc == 0:
        if stage == "auto":
            print("  [OK] Cả 3 bước đã đối chiếu và lưu xong.")
            print("       Vào CH Play -> Gói đăng ký để kiểm tra kỳ thanh toán tiếp theo chỉ còn Ultra.")
        elif stage == "initial":
            print("  [OK] Xong Bước 1! Tiếp theo: chạy 05_Buoc_2_Doi_sang_Ultra.bat với bí danh '%s'." % alias)
        elif stage == "add-ultra":
            print("  [OK] Xong Bước 2! Tiếp theo: chạy 06_Buoc_3_Bo_30GB_chi_giu_Ultra.bat với bí danh '%s'." % alias)
        elif stage == "strip-base":
            print("  [OK] Xong Bước 3! Tài khoản '%s' đã hoàn tất quy trình Plan A." % alias)
    elif rc == 2:
        print("  [!] Bạn chưa xác nhận y, đã chủ động dừng.")
        print("      Các bước đã mua trước đó vẫn được giữ lại trong bí danh '%s'." % alias)
    else:
        print("  [!] Thoát với mã lỗi %d — chưa thấy đơn mới khớp giai đoạn này nên không chuyển bước." % rc)
        if stage == "strip-base":
            print("      Lưu ý: việc gỡ 30GB có thể hẹn hiệu lực vào kỳ tiếp theo; kiểm tra trang Gói đăng ký trên Play trước.")
        else:
            print("      Nếu báo lệch trạng thái, kiểm tra lại bí danh hoặc chạy lại bước trước đó.")
    return rc


STAGES = {
    "menu": stage_menu,
    "envcheck": stage_envcheck,
    "inspect": stage_inspect,
    "auto": lambda: run_stage("auto"),
    "initial": lambda: run_stage("initial"),
    "add-ultra": lambda: run_stage("add-ultra"),
    "strip-base": lambda: run_stage("strip-base"),
    "selftest": stage_selftest,
    "cleanup": stage_cleanup,
    "docs": stage_docs,
}


def main(argv=None):
    console()
    parser = argparse.ArgumentParser(description="Frontend tiếng Việt cho Plan A")
    parser.add_argument("--stage", required=True, choices=sorted(STAGES))
    args = parser.parse_args(argv)
    try:
        return STAGES[args.stage]()
    except KeyboardInterrupt:
        print("\n  Đã hủy bởi người dùng.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
