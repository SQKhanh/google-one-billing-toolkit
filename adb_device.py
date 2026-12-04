"""Cac ham ADB, quyen root (adbd/su), Frida-server, CH Play va Google One."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PKG = "com.google.android.apps.subscriptions.red"
VENDING = "com.android.vending"
BASE = Path(__file__).resolve().parent
RUNTIME_DIR = BASE / ".runtime"

# Thu tu uu tien cong TCP cua MuMu / LDPlayer / Nox (tranh emulator-555x alias)
EMULATOR_PORTS = ("16384", "16416", "16448", "7555", "5555", "62001", "21503")

ADB = None
SERIAL = None
FRIDA_PROCESS = None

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
    "adb.exe",
    "adb",
    os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
    "/opt/homebrew/bin/adb",
    "/usr/local/bin/adb",
    "/usr/bin/adb",
]


def find_adb():
    seen = set()
    for candidate in ADB_CANDIDATES:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if candidate in ("adb", "adb.exe") or Path(candidate).is_file():
            try:
                subprocess.run(
                    [candidate, "version"],
                    capture_output=True,
                    timeout=8,
                    check=True,
                    stdin=subprocess.DEVNULL,
                )
                return candidate
            except Exception:
                continue
    sys.exit("Khong tim thay adb; hay cai Android platform-tools hoac dat bien ADB_PATH.")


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
    """Chay lenh shell voi quyen root (uu tien adbd root neu co, khong thi qua su -c)."""
    if is_adbd_root():
        return sh("shell", cmd, timeout=timeout, check=check)
    return sh("shell", "su -c %s" % _quote_su(cmd), timeout=timeout, check=check)


def note(message):
    print("   %s" % message, flush=True)


def ok(message):
    print("   [OK] %s" % message, flush=True)


def warn(message):
    print("   [!] %s" % message, flush=True)


def is_emulator_serial(serial):
    return serial.startswith("127.0.0.1:") or serial.startswith("emulator-")


def _probe_serial(exe, serial):
    """Doc model, android_id, qemu va trang thai root nhanh (timeout ngan)."""
    probe_cmd = (
        "id; "
        "echo __MOD__; getprop ro.product.model; "
        "echo __QEMU__; getprop ro.kernel.qemu; "
        "echo __AID__; settings get secure android_id 2>/dev/null; "
        "echo __SU__; su -c id 2>/dev/null || true"
    )
    try:
        proc = subprocess.run(
            [exe, "-s", serial, "shell", probe_cmd],
            capture_output=True,
            text=True,
            timeout=5,
            encoding="utf-8",
            errors="replace",
            stdin=subprocess.DEVNULL,
        )
        if proc.returncode != 0:
            return None
        out = proc.stdout or ""
    except Exception:
        return None

    def _section(tag, next_tag=None):
        if tag not in out:
            return ""
        part = out.split(tag, 1)[1]
        if next_tag and next_tag in part:
            part = part.split(next_tag, 1)[0]
        return part.strip()

    def _first_line(tag, next_tag=None):
        text = _section(tag, next_tag)
        return text.splitlines()[0].strip() if text else ""

    head = out.split("__MOD__", 1)[0]
    model = _first_line("__MOD__", "__QEMU__")
    qemu = _first_line("__QEMU__", "__AID__")
    aid = _first_line("__AID__", "__SU__")
    su_out = _section("__SU__")
    adbd_root = "uid=0" in head
    rooted = adbd_root or ("uid=0" in su_out)
    is_tcp = ":" in serial
    is_emu_alias = serial.startswith("emulator-")
    return {
        "serial": serial,
        "model": model or "Android",
        "android_id": aid,
        "rooted": rooted,
        "adbd_root": adbd_root,
        "is_tcp": is_tcp,
        "is_emu_alias": is_emu_alias,
        "is_emulator": is_tcp or is_emu_alias or (qemu == "1"),
    }


def _serial_rank(info):
    return (
        1 if info.get("is_emulator") else 0,
        1 if info["rooted"] else 0,
        1 if info["adbd_root"] else 0,
        1 if info["is_tcp"] else 0,
        0 if info["is_emu_alias"] else 1,
    )


def _mumu_active_instances(adb_exe):
    """Doc danh sach may ao MuMu dang chay tu MuMuManager.exe."""
    instances = []
    try:
        mgr = Path(adb_exe).with_name("MuMuManager.exe")
        if not mgr.is_file():
            return instances
        proc = subprocess.run(
            [str(mgr), "info", "-v", "all"],
            capture_output=True,
            text=True,
            timeout=5,
            encoding="utf-8",
            errors="replace",
            stdin=subprocess.DEVNULL,
        )
        if proc.returncode != 0 or not proc.stdout:
            return instances
        raw = proc.stdout.strip()
        start = raw.find("{")
        if start < 0:
            return instances
        data = json.loads(raw[start:])
        items = list(data.values()) if isinstance(data, dict) else []
        if isinstance(data, dict) and "adb_port" in data:
            items = [data]
        for entry in items:
            if not isinstance(entry, dict) or not entry.get("is_android_started"):
                continue
            port = entry.get("adb_port")
            host = entry.get("adb_host_ip") or "127.0.0.1"
            if port:
                instances.append({
                    "name": entry.get("name") or ("MuMu-" + str(entry.get("index", ""))),
                    "target": "%s:%s" % (host, port),
                })
    except Exception:
        pass
    return instances


def _adb_raw_devices(exe):
    try:
        out = (
            subprocess.run(
                [exe, "devices"],
                capture_output=True,
                text=True,
                timeout=15,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
            ).stdout
            or ""
        )
    except Exception:
        return [], []
    online, offline = [], []
    for line in out.splitlines()[1:]:
        line = line.strip()
        if not line or "\t" not in line:
            continue
        serial, state = [p.strip() for p in line.split("\t", 1)]
        if state == "device":
            online.append(serial)
        elif state in ("offline", "unauthorized"):
            offline.append((serial, state))
    return online, offline


def diagnose_emulator_status(adb=None):
    """Bao cao trang thai MuMu/gia lap neu dang offline hoac bi treo adbd."""
    exe = adb or ADB or find_adb()
    instances = _mumu_active_instances(exe)
    online, offline = _adb_raw_devices(exe)
    emu_offline = [(s, st) for (s, st) in offline if is_emulator_serial(s)]
    return {
        "mumu_running": instances,
        "online": online,
        "emulator_offline": emu_offline,
    }


def describe_devices(adb=None, include_physical=False):
    """Quet gia lap MuMu/Android online, loai bo cong trung va bo qua may that mac dinh."""
    exe = adb or ADB or find_adb()
    instances = _mumu_active_instances(exe)
    if instances:
        for inst in instances:
            try:
                subprocess.run(
                    [exe, "connect", inst["target"]],
                    capture_output=True,
                    timeout=6,
                    stdin=subprocess.DEVNULL,
                )
            except Exception:
                pass
    else:
        online_now, _ = _adb_raw_devices(exe)
        if not any(is_emulator_serial(s) for s in online_now):
            for port in EMULATOR_PORTS:
                try:
                    subprocess.run(
                        [exe, "connect", "127.0.0.1:%s" % port],
                        capture_output=True,
                        timeout=3,
                        stdin=subprocess.DEVNULL,
                    )
                except Exception:
                    pass

    raw_serials, _offline = _adb_raw_devices(exe)
    probed = []
    for serial in raw_serials:
        if not include_physical and not is_emulator_serial(serial):
            continue
        info = _probe_serial(exe, serial)
        if info and (include_physical or info.get("is_emulator")):
            probed.append(info)

    by_identity = {}
    anonymous = []
    for info in sorted(probed, key=_serial_rank, reverse=True):
        aid = info["android_id"]
        if aid and aid != "null":
            key = (info["model"], aid)
            if key not in by_identity:
                by_identity[key] = info
        else:
            anonymous.append(info)

    result = list(by_identity.values()) + anonymous
    result.sort(key=lambda item: (1 if item["rooted"] else 0, 1 if item["is_tcp"] else 0), reverse=True)
    return result


def list_devices(adb=None, include_physical=False):
    """Tra ve danh sach serial duy nhat dang online (mac dinh chi lay MuMu/gia lap)."""
    return [item["serial"] for item in describe_devices(adb, include_physical=include_physical)]


def pick_device(explicit_serial=None):
    global SERIAL
    if explicit_serial:
        try:
            subprocess.run(
                [ADB, "connect", explicit_serial],
                capture_output=True,
                timeout=10,
                stdin=subprocess.DEVNULL,
            )
        except Exception:
            pass
        SERIAL = explicit_serial
        ok("Da chon thiet bi: %s" % SERIAL)
        return SERIAL

    devices = list_devices(ADB)
    if not devices:
        sys.exit("Khong phat hien MuMu/gia lap nao san sang; hay mo MuMu va bat ADB Debugging + ROOT.")
    SERIAL = devices[0]
    ok("Da ket noi thiet bi: %s" % SERIAL)
    return SERIAL


def ensure_root():
    def check(cmd):
        try:
            return sh("shell", cmd, timeout=10)
        except Exception:
            return ""

    if "uid=0" in check("id"):
        ok("Quyen root da san sang (adbd root)")
        return
    if "uid=0" in check("su -c id"):
        ok("Quyen root da san sang (qua su)")
        return
    if SERIAL and not (SERIAL.startswith("emulator-") or ":" in SERIAL):
        try:
            sh("root", timeout=15)
            time.sleep(1.5)
            if "uid=0" in check("id"):
                ok("Quyen root da san sang (sau adb root)")
                return
        except Exception:
            pass
    sys.exit("Thiet bi %s chua co quyen root; hay bat Quyen ROOT trong MuMu hoac cap root cho may." % (SERIAL or ""))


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


def _download_frida_server(version, arch):
    import lzma
    import urllib.request

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    cached = RUNTIME_DIR / ("frida-server-%s" % version)
    if cached.is_file() and cached.stat().st_size > 1_000_000:
        return cached
    url = (
        "https://github.com/frida/frida/releases/download/%s/"
        "frida-server-%s-android-%s.xz" % (version, version, arch)
    )
    note("Dang tai %s" % url)
    packed = Path(tempfile.gettempdir()) / "frida-server.xz"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as response, open(packed, "wb") as target:
        target.write(response.read())
    with lzma.open(packed, "rb") as source, open(cached, "wb") as target:
        target.write(source.read())
    return cached


def ensure_frida_server(port=27042):
    """Dam bao frida-server cung phien ban voi may tinh dang lang nghe cong 27042."""
    global FRIDA_PROCESS
    stop_frida_server()
    try:
        import frida
        version = frida.__version__
    except Exception:
        sys.exit("May tinh chua cai frida; hay chay pip install -r requirements.txt")

    remote = "/data/local/tmp/frida-server-%s" % version
    if not root_sh("ls %s 2>/dev/null || true" % remote, timeout=15):
        abi = sh("shell", "getprop ro.product.cpu.abi") or "x86_64"
        arch = {
            "arm64-v8a": "arm64",
            "armeabi-v7a": "arm",
            "armeabi": "arm",
            "x86_64": "x86_64",
            "x86": "x86",
        }.get(abi, "x86_64")
        local_bin = _download_frida_server(version, arch)
        root_sh("rm -f %s" % remote, timeout=10)
        sh("push", str(local_bin), remote, timeout=180, check=True)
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
            ok("frida-server %s dang lang nghe cong %d" % (version, port))
            return
        if FRIDA_PROCESS.poll() is not None:
            break
        time.sleep(0.5)
    stop_frida_server()
    sys.exit("Khoi dong frida-server that bai; kiem tra quyen root va cong %d." % port)


def ensure_vending():
    """Dam bao tien trinh chinh com.android.vending dang chay (khong force-stop CH Play)."""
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
    warn("CH Play chua chay tien trinh chinh; hay mo san CH Play tren thiet bi roi thu lai.")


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
