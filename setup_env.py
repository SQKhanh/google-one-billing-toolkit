"""setup_env.py -- one-click environment preparation (Python + Frida 16.5.9 + ADB + emulator check)

Performs 4 steps:
  1. Check Python version (Python 3.10-3.13 recommended for frida==16.5.9)
  2. Install frida==16.5.9 (Frida 17+ removed the Java bridge and does not work)
  3. Locate adb (ADB_PATH -> PATH -> MuMu paths -> auto-download platform-tools)
  4. Connect to MuMu Player and run `ultra0.py --check`

Usage: double-click Install_Environment.bat, or run `python setup_env.py`
"""
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
ADB_CANDIDATES = [
    os.environ.get("ADB_PATH", ""),
    r"E:\Netease\MuMuPlayer\nx_main\adb.exe",
    r"E:\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"C:\Program Files (x86)\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"D:\Program Files\Netease\MuMu\nx_main\adb.exe",
    r"D:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMu\nx_main\adb.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
    os.path.expandvars(r"%USERPROFILE%\AppData\Local\Android\Sdk\platform-tools\adb.exe"),
]
PLATFORM_TOOLS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


def step(msg):
    print(f"\n▶ {msg}", flush=True)


def ok(msg):
    print(f"   ✅ {msg}", flush=True)


def warn(msg):
    print(f"   ⚠️  {msg}", flush=True)


def die(msg):
    print(f"\n❌ {msg}", flush=True)
    sys.exit(1)


def check_python():
    step("Checking Python version")
    v = sys.version_info
    print(f"   {platform.python_version()}  ({platform.architecture()[0]})")
    if v < (3, 9):
        die("Python version is too old. Please install Python 3.10–3.13: https://www.python.org/downloads/")
    ok("Python version OK")


def install_frida():
    step("Installing frida 16.5.9 (required for Java bridge injection)")
    try:
        import frida
        if frida.__version__.startswith("16."):
            ok(f"frida {frida.__version__} is already installed")
            return
        warn(f"Found frida {frida.__version__} (17.x is incompatible), downgrading to 16.5.9…")
    except Exception:
        pass

    cmds = [
        [sys.executable, "-m", "pip", "install", "--no-cache-dir", "frida==16.5.9"],
        [sys.executable, "-m", "pip", "install", "--no-cache-dir",
         "-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "frida==16.5.9"],
    ]
    for c in cmds:
        print("   " + " ".join(c[2:]))
        r = subprocess.run(c, capture_output=True, text=True, errors="ignore")
        if r.returncode == 0:
            break
        err_tail = (r.stderr or r.stdout).strip().splitlines()
        if err_tail:
            print("   " + err_tail[-1][:160])
    try:
        import importlib
        import frida
        importlib.reload(frida)
        ok(f"Installed frida {frida.__version__}")
    except Exception as e:
        die(f"Failed to install frida==16.5.9: {e}\n   Try manually with Python 3.10–3.13: pip install frida==16.5.9")


def download_platform_tools():
    dest = BASE / "platform-tools"
    print(f"   Downloading platform-tools to {dest}")
    tmp = Path(tempfile.gettempdir()) / "platform-tools.zip"
    with urllib.request.urlopen(PLATFORM_TOOLS_URL, timeout=180) as r, open(tmp, "wb") as f:
        f.write(r.read())
    with zipfile.ZipFile(tmp) as z:
        z.extractall(BASE)
    tmp.unlink(missing_ok=True)
    adb = dest / "adb.exe"
    if adb.exists():
        ok(f"platform-tools ready: {adb}")
        return str(adb)
    die("Extracted platform-tools but adb.exe was not found")


def find_adb():
    step("Locating adb")
    for c in ADB_CANDIDATES:
        if not c or c in ("adb", "adb.exe"):
            continue
        if Path(c).exists():
            ok(f"Using {c}")
            return c
    w = shutil.which("adb")
    if w:
        ok(f"Using {w} from PATH")
        return w
    warn("adb not found locally, downloading platform-tools automatically")
    return download_platform_tools()


def connect_emulator(adb):
    step("Connecting to emulator")
    ports = ["5555", "16384", "7555", "16416", "21503", "62001"]
    for p in ports:
        subprocess.run([adb, "connect", f"127.0.0.1:{p}"], capture_output=True, text=True, errors="ignore")
    out = subprocess.run([adb, "devices"], capture_output=True, text=True, errors="ignore").stdout
    devices = [l.split("\t")[0] for l in out.splitlines()[1:] if "\tdevice" in l]
    if not devices:
        warn("No ADB devices connected. Make sure MuMu Player is running and ADB Debugging is enabled in Settings")
        print("   " + out.strip().replace("\n", "\n   "))
        return None
    ok(f"Connected: {', '.join(devices)}")
    return devices[0]


def run_check(adb, serial):
    step("Running environment check (ultra0.py --check)")
    env = dict(os.environ)
    env["ADB_PATH"] = adb
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "ultra0.py", "--check"], cwd=str(BASE),
                       env=env, capture_output=True, encoding="utf-8", errors="ignore")
    print(r.stdout.strip() or r.stderr.strip())
    return r.returncode == 0


def main():
    print("=" * 60)
    print("  Google AI Pro 2-Year Script - Environment Setup")
    print("=" * 60)
    check_python()
    install_frida()
    adb = find_adb()
    serial = connect_emulator(adb)

    if serial:
        good = run_check(adb, serial)
        print("\n" + "=" * 60)
        if good:
            print("  ✅ Environment is ready. Double-click '2_Step1_Pro_12Months.bat' to begin.")
        else:
            print("  ⚠️  Some checks did not pass. Review the messages above (make sure Play Store is open).")
        print("=" * 60)
    else:
        print("\nLaunch MuMu Player with Root & ADB Debugging enabled, then run this setup again.")


if __name__ == "__main__":
    main()
