#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tự kiểm tra và sửa môi trường cho Plan A (Google AI Ultra 3 bước).

Được gọi bởi 01_Kiem_tra_va_sua_moi_truong.bat. Các mục kiểm tra:
  Python, frida 16.x, adb, kết nối MuMu/thiết bị, root (adbd hoặc su),
  CH Play, Google One, module Billing 9.1.0, frida-server, quyền ghi thư mục.

Cách dùng:
  python plan_a_envcheck.py            Chỉ kiểm tra
  python plan_a_envcheck.py --fix      Kiểm tra và tự sửa
  python plan_a_envcheck.py --fix --prefetch-frida-server
"""

import argparse
import lzma
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORT_DIR = BASE / "multiline-ultra-report"
RUNTIME_DIR = BASE / ".runtime"
ENV_LOCAL = BASE / "_env.local.bat"
MODULE_APK = BASE / "modules" / "module_910.apk"

PKG_ONE = "com.google.android.apps.subscriptions.red"
PKG_PLAY = "com.android.vending"
FRIDA_SPEC = "frida==16.5.9"
FRIDA_MAJOR = 16

EMULATOR_PORTS = ("5555", "16384", "7555", "16416", "62001", "21503")

ADB_CANDIDATES = [
    os.environ.get("ADB_PATH", ""),
    r"E:\Netease\MuMuPlayer\nx_main\adb.exe",
    r"E:\Netease\MuMuPlayer-12.0\shell\adb.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
    r"E:\MuMu\MuMuPlayer\nx_main\adb.exe",
    r"E:\MuMu\MuMuPlayer\nx_device\12.0\shell\adb.exe",
    r"E:\MuMu\MuMuPlayer\nx_device\15.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMu\emulator\nemu\vmonitor\bin\adb_server.exe",
    r"C:\Program Files\Netease\MuMu\nx_main\adb.exe",
    r"D:\Program Files\Netease\MuMu\nx_main\adb.exe",
    r"C:\Program Files (x86)\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\LDPlayer\LDPlayer9\adb.exe",
    r"C:\LDPlayer\LDPlayer4.0\adb.exe",
    r"C:\Program Files\Nox\bin\adb.exe",
    r"C:\Program Files (x86)\Nox\bin\adb.exe",
]

ADB = None
SERIAL = None
FAILS = []
WARNS = []


def ok(msg):
    print("   [OK] %s" % msg, flush=True)


def warn(msg):
    print("   [!]  %s" % msg, flush=True)
    WARNS.append(msg)


def bad(msg):
    print("   [X]  %s" % msg, flush=True)
    FAILS.append(msg)


def note(msg):
    print("   ... %s" % msg, flush=True)


def head(msg):
    print("\n== %s ==" % msg, flush=True)


def run(cmd, timeout=120):
    try:
        proc = subprocess.run(
            cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL
        )
        return (
            proc.returncode,
            proc.stdout.decode("utf-8", "ignore").strip(),
            proc.stderr.decode("utf-8", "ignore").strip(),
        )
    except FileNotFoundError:
        return 127, "", "Không tìm thấy lệnh: %s" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "", "Quá thời gian chờ: %s" % " ".join(cmd)
    except Exception as exc:  # noqa: BLE001
        return 1, "", str(exc)


def sh(*args, timeout=60):
    if not ADB:
        return ""
    cmd = [ADB] + (["-s", SERIAL] if SERIAL else []) + list(args)
    code, out, _err = run(cmd, timeout=timeout)
    return out if code == 0 else ""


def _quote_su(cmd: str) -> str:
    return "'" + cmd.replace("'", "'\"'\"'") + "'"


def root_sh(cmd, timeout=60):
    if "uid=0" in sh("shell", "id", timeout=10):
        return sh("shell", cmd, timeout=timeout)
    return sh("shell", "su -c %s" % _quote_su(cmd), timeout=timeout)


def check_python():
    head("Python")
    version = "%d.%d.%d" % sys.version_info[:3]
    if sys.version_info < (3, 9):
        bad("Python %s quá cũ (cần 3.9+, khuyên dùng 3.12): %s" % (version, sys.executable))
        return False
    ok("Python %s (%s)" % (version, sys.executable))
    if "WindowsApps" in sys.executable:
        warn("Đang dùng bản Python placeholder của Microsoft Store; nên dùng Python cài trực tiếp hoặc .venv")
    return True


def frida_version():
    code, out, _err = run([sys.executable, "-c", "import frida;print(frida.__version__)"], timeout=120)
    if code != 0 or not out:
        return ""
    return out.splitlines()[-1].strip()


def install_frida():
    variants = [
        ([], "PyPI mặc định"),
        (["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"], "mirror Tsinghua"),
        (["-i", "https://mirrors.aliyun.com/pypi/simple/"], "mirror Aliyun"),
    ]
    for extra, label in variants:
        note("pip install %s (%s)" % (FRIDA_SPEC, label))
        code, out, err = run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"] + extra + [FRIDA_SPEC],
            timeout=1800,
        )
        if code == 0:
            ok("Đã cài frida (%s)" % label)
            return True
        tail = (err or out).splitlines()[-3:]
        warn("Cài đặt thất bại (%s): %s" % (label, " / ".join(tail)))
    return False


def check_frida(fix):
    head("frida (máy tính)")
    version = frida_version()
    if version and version.split(".")[0] == str(FRIDA_MAJOR):
        ok("frida %s (đúng yêu cầu 16.x)" % version)
        return version
    if version:
        bad("frida hiện tại là %s, không tương thích (cần 16.x vì bản 17+ bỏ Java bridge)" % version)
        if fix and install_frida():
            version = frida_version()
            if version and version.split(".")[0] == str(FRIDA_MAJOR):
                ok("Đã sửa về frida %s" % version)
                return version
        return ""
    bad("Chưa cài frida trong Python đang dùng (%s)" % sys.executable)
    if fix and install_frida():
        version = frida_version()
        if version and version.split(".")[0] == str(FRIDA_MAJOR):
            ok("Đã cài xong frida %s" % version)
            return version
        bad("Đã cài nhưng không phải bản 16.x: %s" % (version or "không rõ"))
        return ""
    return ""


def find_adb():
    global ADB
    head("adb")
    found = ""
    for candidate in ADB_CANDIDATES:
        if not candidate:
            continue
        path = Path(candidate)
        if not path.is_file():
            continue
        code, _out, _err = run([str(path), "version"], timeout=20)
        if code == 0:
            found = str(path)
            break
    if not found:
        which = shutil.which("adb")
        if which and Path(which).is_file():
            code, _out, _err = run([which, "version"], timeout=20)
            if code == 0:
                found = which
    if not found:
        bad("Không tìm thấy adb.exe; hãy cài Android platform-tools hoặc MuMu Player")
        return ""
    ADB = found
    ok("adb: %s" % found)
    run([ADB, "start-server"], timeout=60)
    return found


def pick_device(fix):
    global SERIAL
    head("Kết nối thiết bị")
    out = sh("devices", timeout=30)
    lines = [line for line in out.splitlines()[1:] if "\tdevice" in line]
    if not lines and fix:
        for port in EMULATOR_PORTS:
            note("Đang thử adb connect 127.0.0.1:%s" % port)
            run([ADB, "connect", "127.0.0.1:%s" % port], timeout=15)
        out = sh("devices", timeout=30)
        lines = [line for line in out.splitlines()[1:] if "\tdevice" in line]
    if not lines:
        bad("Chưa thấy thiết bị: hãy khởi động MuMu và bật «Gỡ lỗi ADB» + «Quyền ROOT»")
        return False
    serials = [line.split("\t")[0] for line in lines]
    SERIAL = serials[0]
    ok("Thiết bị: %s (tổng %d: %s)" % (SERIAL, len(serials), ", ".join(serials)))
    if len(serials) > 1:
        note("Đang có nhiều cổng ADB trỏ cùng thiết bị; script sẽ dùng %s" % SERIAL)
    return True


def check_root():
    head("Quyền ROOT")
    uid = sh("shell", "id", timeout=10)
    if "uid=0" in uid:
        ok("Đã có root (adbd): %s" % uid.split(" ")[0])
        return True
    uid = sh("shell", "su -c id", timeout=10)
    if "uid=0" in uid:
        ok("Đã có root (qua su): %s" % uid.split(" ")[0])
        return True
    sh("root", timeout=15)
    time.sleep(1.5)
    uid = sh("shell", "id", timeout=10)
    if "uid=0" in uid:
        ok("Đã có root (sau adb root): %s" % uid.split(" ")[0])
        return True
    bad("Thiết bị chưa có root: vào Cài đặt MuMu -> bật Quyền ROOT rồi khởi động lại giả lập")
    return False


def check_packages():
    head("CH Play / Google One")
    have = sh("shell", "pm list packages", timeout=60)
    if PKG_PLAY in have:
        ok("Đã cài CH Play (%s)" % PKG_PLAY)
    else:
        bad("Thiếu CH Play (%s): cần bản giả lập có dịch vụ Google (GMS)" % PKG_PLAY)
    if PKG_ONE in have:
        ok("Đã cài Google One (%s)" % PKG_ONE)
    else:
        bad("Thiếu Google One (%s) — hãy mở CH Play trên giả lập để cài Google One trước" % PKG_ONE)
        return False
    ps_out = root_sh("ps -ef | grep -E ' com\\.android\\.vending$' || true", timeout=15)
    if "com.android.vending" in ps_out:
        ok("Tiến trình chính CH Play đang chạy")
    else:
        warn("CH Play hiện chưa chạy nền; hãy mở sẵn CH Play trên MuMu trước khi chạy bước mua")
    return True


def check_module():
    head("Module Billing 9.1.0")
    if not MODULE_APK.is_file():
        bad("Thiếu file module cục bộ: %s" % MODULE_APK)
        return False
    size = MODULE_APK.stat().st_size
    try:
        with zipfile.ZipFile(MODULE_APK) as archive:
            broken = archive.testzip()
        if broken:
            bad("File APK module bị hỏng: %s" % broken)
            return False
    except Exception as exc:  # noqa: BLE001
        bad("Không đọc được APK module: %s" % exc)
        return False
    ok("modules/module_910.apk nguyên vẹn (%d bytes)" % size)
    return True


def device_abi():
    abi = sh("shell", "getprop ro.product.cpu.abi", timeout=20).strip()
    return abi or "x86_64"


def prefetch_frida_server(version):
    head("frida-server (trên thiết bị)")
    if not version or not ADB or not SERIAL:
        warn("Bỏ qua: cần frida trên máy và kết nối thiết bị ổn định")
        return False
    remote = "/data/local/tmp/frida-server-%s" % version
    if root_sh("ls %s 2>/dev/null || true" % remote, timeout=15):
        ok("Thiết bị đã có sẵn %s" % remote)
        return True
    abi = device_abi()
    arch = {
        "arm64-v8a": "arm64",
        "armeabi-v7a": "arm",
        "armeabi": "arm",
        "x86_64": "x86_64",
        "x86": "x86",
    }.get(abi, "x86_64")
    url = (
        "https://github.com/frida/frida/releases/download/%s/"
        "frida-server-%s-android-%s.xz" % (version, version, arch)
    )
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    packed = RUNTIME_DIR / ("frida-server-%s.xz" % version)
    raw = RUNTIME_DIR / ("frida-server-%s" % version)
    if not raw.is_file():
        note("Đang tải %s" % url)
        try:
            with urllib.request.urlopen(url, timeout=180) as response, open(packed, "wb") as target:
                target.write(response.read())
            with lzma.open(packed, "rb") as source, open(raw, "wb") as target:
                target.write(source.read())
            packed.unlink(missing_ok=True)
            ok("Đã tải và giải nén (%d bytes)" % raw.stat().st_size)
        except Exception as exc:  # noqa: BLE001
            bad("Tải frida-server thất bại: %s (có thể chép tay vào %s)" % (exc, remote))
            return False
    root_sh("rm -f %s" % remote, timeout=10)
    code, out, err = run([ADB, "-s", SERIAL, "push", str(raw), remote], timeout=180)
    if code != 0:
        bad("Đẩy vào thiết bị thất bại: %s" % (err or out))
        return False
    root_sh("chmod 755 %s" % remote, timeout=30)
    ok("Đã đẩy %s (%s / %s)" % (remote, abi, arch))
    return True


def check_dirs():
    head("Thư mục làm việc")
    try:
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        probe = REPORT_DIR / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        ok("Thư mục trạng thái ghi được: %s" % REPORT_DIR)
    except Exception as exc:  # noqa: BLE001
        bad("Không ghi được vào thư mục làm việc (%s): hãy dời thư mục ra ngoài Desktop/ổ khác" % exc)
        return False
    ok("Thư mục script: %s" % BASE)
    return True


def write_env_local(adb_path):
    if not adb_path:
        return
    try:
        content = (
            "@echo off\n"
            "rem generated by plan_a_envcheck.py - do not edit (ASCII only on purpose)\n"
            'set "ADB_PATH=%s"\n' % adb_path
        )
        with open(ENV_LOCAL, "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(content)
        ok("Đã lưu %s (các file .bat khác sẽ dùng lại đường dẫn adb này)" % ENV_LOCAL.name)
    except Exception as exc:  # noqa: BLE001
        warn("Ghi _env.local.bat thất bại: %s" % exc)


def check_pip_health():
    head("pip")
    code, out, _err = run([sys.executable, "-m", "pip", "--version"], timeout=120)
    if code == 0:
        ok(out.splitlines()[0])
        return True
    warn("pip không khả dụng (%s -m ensurepip --upgrade để sửa nếu cần)" % sys.executable)
    return False


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Kiểm tra và tự sửa môi trường Plan A")
    parser.add_argument("--fix", action="store_true", help="Tự động sửa các mục hỗ trợ")
    parser.add_argument("--prefetch-frida-server", action="store_true", help="Tải sẵn và đẩy frida-server lên thiết bị")
    parser.add_argument("--skip-device", action="store_true", help="Chỉ kiểm tra trên máy tính, bỏ qua thiết bị")
    args = parser.parse_args(argv)

    print("=" * 64)
    print("  Kiểm tra môi trường Plan A%s" % (" (chế độ tự sửa)" if args.fix else " (chỉ kiểm tra)"))
    print("=" * 64)

    check_python()
    check_pip_health()
    version = check_frida(args.fix)
    adb_path = find_adb()
    check_dirs()
    check_module()
    write_env_local(adb_path)

    if args.skip_device:
        warn("Đã bỏ qua kiểm tra thiết bị (--skip-device)")
    elif adb_path and pick_device(args.fix):
        check_root()
        check_packages()
        if args.prefetch_frida_server:
            prefetch_frida_server(version)
        else:
            if version and not root_sh("ls /data/local/tmp/frida-server-%s 2>/dev/null || true" % version, timeout=20):
                note("Thiết bị chưa có frida-server (sẽ tự tải khi chạy lần đầu)")

    print("\n" + "=" * 64)
    if FAILS:
        print("  Chưa đạt %d mục:" % len(FAILS))
        for item in FAILS:
            print("   - %s" % item)
        print("\n  Hãy xử lý các mục [X] ở trên rồi chạy lại bước kiểm tra.")
        return 1
    if WARNS:
        print("  Đạt, có %d lưu ý:" % len(WARNS))
        for item in WARNS:
            print("   - %s" % item)
    print("  Môi trường đã sẵn sàng! Tiếp theo: chạy 02_Xem_Offer_va_Goi_hien_tai.bat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
