"""Các hàm adb, quyền root (adbd/su), Frida và Google One cho Plan A."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PKG = "com.google.android.apps.subscriptions.red"
VENDING = "com.android.vending"
ADB = None
SERIAL = None
FRIDA_PROCESS = None

ADB_CANDIDATES = [
    os.environ.get("ADB_PATH", ""),
    r"E:\Netease\MuMuPlayer\nx_main\adb.exe",
    r"E:\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMu\emulator\nemu\vmonitor\bin\adb_server.exe",
    r"C:\Program Files\Netease\MuMu\nx_main\adb.exe",
    r"D:\Program Files\Netease\MuMu\nx_main\adb.exe",
    r"C:\Program Files (x86)\Netease\MuMuPlayer-12.0\shell\adb.exe",
    "adb.exe", "adb",
    os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
    "/opt/homebrew/bin/adb", "/usr/local/bin/adb", "/usr/bin/adb",
]


def find_adb():
    for candidate in ADB_CANDIDATES:
        if not candidate:
            continue
        if candidate in ("adb", "adb.exe") or Path(candidate).exists():
            try:
                subprocess.run([candidate, "version"], capture_output=True, timeout=5)
                return candidate
            except Exception:
                continue
    sys.exit("Không tìm thấy adb; vui lòng cài Android platform-tools hoặc đặt biến ADB_PATH")


def sh(*args, timeout=60, check=False):
    command = [ADB] + (["-s", SERIAL] if SERIAL else []) + list(args)
    result = subprocess.run(
        command, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL
    )
    if check and result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "ignore")[:300])
    return result.stdout.decode("utf-8", "ignore").strip()


def _quote_su(cmd: str) -> str:
    return "'" + cmd.replace("'", "'\"'\"'") + "'"


def is_adbd_root() -> bool:
    try:
        return "uid=0" in sh("shell", "id", timeout=10)
    except Exception:
        return False


def root_sh(cmd: str, timeout=60, check=False) -> str:
    """Chạy lệnh shell với quyền root (ưu tiên adbd root nếu có, không thì qua su -c)."""
    if is_adbd_root():
        return sh("shell", cmd, timeout=timeout, check=check)
    return sh("shell", "su -c %s" % _quote_su(cmd), timeout=timeout, check=check)


def note(message):
    print("   %s" % message, flush=True)


def ok(message):
    print("   [OK] %s" % message, flush=True)


def warn(message):
    print("   [!] %s" % message, flush=True)


def pick_device():
    global SERIAL
    output = sh("devices")
    lines = [line for line in output.splitlines()[1:] if "\tdevice" in line]
    if not lines:
        for port in ("5555", "16384", "7555", "16416", "62001", "21503"):
            try:
                sh("connect", "127.0.0.1:%s" % port, timeout=10)
            except Exception:
                pass
            output = sh("devices")
            lines = [line for line in output.splitlines()[1:] if "\tdevice" in line]
            if lines:
                note("Đã kết nối giả lập 127.0.0.1:%s" % port)
                break
    if not lines:
        sys.exit("Không phát hiện thiết bị; hãy mở MuMu và bật gỡ lỗi ADB")
    SERIAL = lines[0].split("\t")[0]
    ok("Đã kết nối thiết bị: %s" % SERIAL)


def ensure_root():
    def check(cmd):
        try:
            return sh("shell", cmd, timeout=10)
        except Exception:
            return ""

    if "uid=0" in check("id"):
        ok("Quyền root đã sẵn sàng (adbd root)")
        return
    if "uid=0" in check("su -c id"):
        ok("Quyền root đã sẵn sàng (qua su)")
        return
    try:
        sh("root", timeout=15)
        time.sleep(1.5)
        if "uid=0" in check("id"):
            ok("Quyền root đã sẵn sàng (sau adb root)")
            return
    except Exception:
        pass
    sys.exit("Thiết bị chưa có quyền root; bật «Quyền ROOT» trong cài đặt MuMu rồi khởi động lại")


def kill_frida_processes():
    try:
        root_sh("killall -9 frida-server 2>/dev/null || true", timeout=15)
        root_sh("ps -A | grep frida | awk '{print $2}' | xargs -r kill -9", timeout=15)
    except Exception:
        pass


def stop_frida_server():
    global FRIDA_PROCESS
    if FRIDA_PROCESS and FRIDA_PROCESS.poll() is None:
        try:
            FRIDA_PROCESS.terminate()
            FRIDA_PROCESS.wait(timeout=3)
        except Exception:
            try:
                FRIDA_PROCESS.kill()
            except Exception:
                pass
    FRIDA_PROCESS = None
    kill_frida_processes()


def ensure_frida_server(port=27042):
    """Đảm bảo frida-server chạy đúng phiên bản trùng với máy tính (hỗ trợ su trên MuMu)."""
    global FRIDA_PROCESS
    stop_frida_server()
    try:
        import frida
        version = frida.__version__
    except Exception:
        sys.exit("Máy tính chưa cài frida; hãy chạy pip install -r requirements.txt")
    remote = "/data/local/tmp/frida-server-%s" % version
    if not root_sh("ls %s 2>/dev/null || true" % remote, timeout=15):
        abi = sh("shell", "getprop ro.product.cpu.abi") or "x86_64"
        arch = {
            "arm64-v8a": "arm64", "armeabi-v7a": "arm", "armeabi": "arm",
            "x86_64": "x86_64", "x86": "x86",
        }.get(abi, "x86_64")
        import lzma
        import urllib.request
        url = (
            "https://github.com/frida/frida/releases/download/%s/"
            "frida-server-%s-android-%s.xz" % (version, version, arch)
        )
        note("Đang tải %s" % url)
        packed = Path(tempfile.gettempdir()) / "plan-a-frida-server.xz"
        raw = Path(tempfile.gettempdir()) / "plan-a-frida-server"
        with urllib.request.urlopen(url, timeout=120) as response, open(packed, "wb") as target:
            target.write(response.read())
        with lzma.open(packed, "rb") as source, open(raw, "wb") as target:
            target.write(source.read())
        root_sh("rm -f %s" % remote, timeout=10)
        sh("push", str(raw), remote, timeout=180, check=True)
        root_sh("chmod 755 %s" % remote, check=True)

    run_cmd = "%s -l 0.0.0.0:%d" % (remote, port)
    shell_arg = run_cmd if is_adbd_root() else ("su -c %s" % _quote_su(run_cmd))
    command = [ADB] + (["-s", SERIAL] if SERIAL else []) + ["shell", shell_arg]
    FRIDA_PROCESS = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(30):
        out = ""
        try:
            out = root_sh("ss -ltn 2>/dev/null | grep ':%d' || true" % port, timeout=10)
        except Exception:
            pass
        if ":%d" % port in out:
            ok("frida-server %s đang lắng nghe cổng %d" % (version, port))
            return
        if FRIDA_PROCESS.poll() is not None:
            break
        time.sleep(0.5)
    stop_frida_server()
    sys.exit("Khởi động frida-server thất bại; hãy kiểm tra quyền root và cổng %d" % port)


def ensure_vending():
    """Đảm bảo tiến trình chính com.android.vending đang chạy (tuyệt đối không force-stop CH Play trên MuMu)."""
    def _vending_up():
        try:
            out = root_sh("ps -ef | grep -E ' com\\.android\\.vending$' || true", timeout=10)
            return "com.android.vending" in out
        except Exception:
            return False

    if _vending_up():
        return
    sh("shell", "am start -n %s/com.google.android.finsky.activities.MainActivity" % VENDING, timeout=20)
    for _ in range(15):
        time.sleep(1)
        if _vending_up():
            time.sleep(2)
            return
    warn("CH Play chưa chạy tiến trình chính; hãy mở sẵn CH Play trên MuMu rồi thử lại")


def ensure_network():
    proxy = sh("shell", "settings get global http_proxy")
    if proxy and proxy not in ("null", ":0"):
        sh("shell", "settings put global http_proxy :0")
        warn("Đã xóa proxy thiết bị (trước đó: %s)" % proxy)
    for package in ("com.github.metacubex.clash.meta", "com.github.kr328.clash"):
        if sh("shell", "pm list packages | grep -q %s && echo yes" % package):
            sh("shell", "am force-stop %s" % package)
            warn("Đã tạm tắt %s để tránh chặn mạng Play" % package)


def launch_app():
    sh("shell", "am force-stop %s" % PKG)
    time.sleep(0.6)
    sh("shell", "am start -n %s/.main.MainActivity" % PKG)
    for attempt in range(20):
        time.sleep(0.8)
        pid = root_sh("pidof %s || true" % PKG, timeout=10)
        first = pid.strip().split()[0] if pid.strip() else ""
        if first.isdigit():
            if attempt >= 2:
                time.sleep(1.5)
            return int(first)
    sh("shell", "am start -n %s/%s.LauncherActivity" % (PKG, PKG))
    for _ in range(10):
        time.sleep(1)
        pid = root_sh("pidof %s || true" % PKG, timeout=10)
        first = pid.strip().split()[0] if pid.strip() else ""
        if first.isdigit():
            time.sleep(2)
            return int(first)
    return 0
