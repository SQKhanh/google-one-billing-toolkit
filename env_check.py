#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tu kiem tra va sua moi truong cho Google AI Pro Free Trial Stack.

Cac muc kiem tra:
  Python, frida 16.x, adb, ket noi thiet bi/MuMu, quyen root (adbd hoac su),
  CH Play, Google One, module Billing 9.1.0, va tai san frida-server.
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

import adb_device

BASE = Path(__file__).resolve().parent
RUNTIME_DIR = BASE / ".runtime"
ENV_LOCAL = BASE / "_env.local.bat"
MODULE_APK = BASE / "modules" / "module_910.apk"

PKG_ONE = "com.google.android.apps.subscriptions.red"
PKG_PLAY = "com.android.vending"
FRIDA_SPEC = "frida==16.5.9"
FRIDA_MAJOR = 16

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
        return 127, "", "Khong tim thay lenh: %s" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "", "Qua thoi gian cho: %s" % " ".join(cmd)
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
        bad("Python %s qua cu (can 3.9+, khuyen dung 3.12): %s" % (version, sys.executable))
        return False
    ok("Python %s (%s)" % (version, sys.executable))
    if "WindowsApps" in sys.executable:
        warn("Dang dung ban placeholder cua Microsoft Store; nen dung Python cai truc tiep hoac .venv")
    return True


def frida_version():
    code, out, _err = run([sys.executable, "-c", "import frida;print(frida.__version__)"], timeout=120)
    if code != 0 or not out:
        return ""
    lines = out.splitlines()
    return lines[-1].strip() if lines else ""


def install_frida():
    variants = [
        ([], "PyPI mac dinh"),
        (["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"], "mirror Tsinghua"),
    ]
    for extra, label in variants:
        note("pip install %s (%s)" % (FRIDA_SPEC, label))
        code, out, err = run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"] + extra + [FRIDA_SPEC],
            timeout=1800,
        )
        if code == 0:
            ok("Da cai frida (%s)" % label)
            return True
        tail = (err or out).splitlines()[-3:]
        warn("Cai dat that bai (%s): %s" % (label, " / ".join(tail)))
    return False


def check_frida(fix):
    head("frida (may tinh)")
    version = frida_version()
    if version and version.split(".")[0] == str(FRIDA_MAJOR):
        ok("frida %s (dung yeu cau 16.x)" % version)
        return version
    if version:
        bad("frida hien tai la %s, khong tuong thich (can 16.x vi ban 17+ bo Java bridge)" % version)
        if fix and install_frida():
            version = frida_version()
            if version and version.split(".")[0] == str(FRIDA_MAJOR):
                ok("Da sua ve frida %s" % version)
                return version
        return ""
    bad("Chua cai frida trong Python dang dung (%s)" % sys.executable)
    if fix and install_frida():
        version = frida_version()
        if version and version.split(".")[0] == str(FRIDA_MAJOR):
            ok("Da cai xong frida %s" % version)
            return version
        bad("Da cai nhung khong phai ban 16.x: %s" % (version or "khong ro"))
        return ""
    return ""


def find_adb():
    global ADB
    head("adb")
    found = ""
    for candidate in adb_device.ADB_CANDIDATES:
        if not candidate:
            continue
        if candidate in ("adb", "adb.exe"):
            which = shutil.which(candidate)
            if not which:
                continue
            path = Path(which)
        else:
            path = Path(candidate)
        if not path.is_file():
            continue
        code, _out, _err = run([str(path), "version"], timeout=20)
        if code == 0:
            found = str(path)
            break
    if not found:
        bad("Khong tim thay adb.exe; hay cai Android platform-tools hoac MuMu Player va them vao PATH / ADB_PATH")
        return ""
    ADB = found
    adb_device.ADB = found
    ok("adb: %s" % found)
    run([ADB, "start-server"], timeout=60)
    return found


def pick_device(fix, explicit_serial=None, allow_usb=False):
    global SERIAL
    head("Ket noi thiet bi (MuMu / gia lap)")
    if explicit_serial:
        run([ADB, "connect", explicit_serial], timeout=10)
    probed = adb_device.describe_devices(ADB, include_physical=allow_usb or bool(explicit_serial))
    if not probed:
        diag = adb_device.diagnose_emulator_status(ADB)
        if diag["mumu_running"] or diag["emulator_offline"]:
            mumu_desc = ", ".join("%s (%s)" % (i["name"], i["target"]) for i in diag["mumu_running"]) or "(MuMu)"
            off_desc = ", ".join("%s=%s" % pair for pair in diag["emulator_offline"]) or "khong phan hoi"
            bad("MuMu dang chay nhung ADB chua san sang (%s | trang thai: %s)." % (mumu_desc, off_desc))
            note("Thu tat han may ao MuMu do roi mo lai (dam bao da bat Quyen ROOT + ADB Debugging).")
        else:
            bad("Chua thay MuMu/gia lap nao dang chay (da bo qua dien thoai USB). Hay mo MuMu truoc.")
        return False

    if explicit_serial:
        if explicit_serial.isdigit():
            idx = int(explicit_serial) - 1
            if 0 <= idx < len(probed):
                SERIAL = probed[idx]["serial"]
        if not SERIAL:
            matched = [d["serial"] for d in probed if d["serial"] == explicit_serial]
            SERIAL = matched[0] if matched else explicit_serial
    else:
        rooted = [d for d in probed if d["rooted"]]
        SERIAL = (rooted[0] if rooted else probed[0])["serial"]

    summary = ", ".join(
        "%s (%s, %s)" % (d["serial"], d["model"], "ROOT" if d["rooted"] else "chua root")
        for d in probed
    )
    ok("Thiet bi kiem tra: %s" % SERIAL)
    if len(probed) > 1:
        note("Cac gia lap dang thay: %s" % summary)
    return True


def check_root():
    head("Quyen ROOT")
    uid = sh("shell", "id", timeout=10)
    if "uid=0" in uid:
        ok("Da co root (adbd): %s" % uid.split(" ")[0])
        return True
    uid = sh("shell", "su -c id", timeout=10)
    if "uid=0" in uid:
        ok("Da co root (qua su): %s" % uid.split(" ")[0])
        return True
    if SERIAL and not (SERIAL.startswith("emulator-") or ":" in SERIAL):
        sh("root", timeout=15)
        time.sleep(1.5)
        uid = sh("shell", "id", timeout=10)
        if "uid=0" in uid:
            ok("Da co root (sau adb root): %s" % uid.split(" ")[0])
            return True
    bad("Thiet bi %s chua co root: bat Quyen ROOT trong MuMu hoac cap root cho may" % (SERIAL or ""))
    return False


def check_packages(has_root):
    head("CH Play / Google One")
    play = sh("shell", "pm path %s 2>/dev/null || true" % PKG_PLAY, timeout=15)
    one = sh("shell", "pm path %s 2>/dev/null || true" % PKG_ONE, timeout=15)
    if "package:" in play:
        ok("Da cai CH Play (%s)" % PKG_PLAY)
    else:
        bad("Chua cai CH Play (%s)" % PKG_PLAY)
    if "package:" in one:
        ok("Da cai Google One (%s)" % PKG_ONE)
    else:
        bad("Chua cai Google One (%s) — hay cai tu CH Play" % PKG_ONE)
    if has_root:
        ps_vending = root_sh("ps -ef | grep -E ' com\\.android\\.vending$' || true", timeout=15)
        if PKG_PLAY in ps_vending:
            ok("Tien trinh chinh CH Play dang chay")
        else:
            warn("CH Play chua mo san — hay mo san CH Play tren thiet bi (tranh tat ngang)")


def check_module():
    head("Module Billing 9.1.0")
    if not MODULE_APK.is_file():
        bad("Thieu %s" % MODULE_APK)
        return False
    try:
        with zipfile.ZipFile(MODULE_APK) as archive:
            broken = archive.testzip()
        if broken:
            bad("File ben trong %s bi hong (%s)" % (MODULE_APK.name, broken))
            return False
    except Exception as exc:  # noqa: BLE001
        bad("Doc %s that bai: %s" % (MODULE_APK.name, exc))
        return False
    ok("modules/module_910.apk nguyen ven (%d bytes)" % MODULE_APK.stat().st_size)
    return True


def prefetch_frida_server(version):
    if not version:
        return
    head("frida-server (tren thiet bi)")
    remote = "/data/local/tmp/frida-server-%s" % version
    abi = sh("shell", "getprop ro.product.cpu.abi", timeout=15) or "x86_64"
    arch = {
        "arm64-v8a": "arm64",
        "armeabi-v7a": "arm",
        "armeabi": "arm",
        "x86_64": "x86_64",
        "x86": "x86",
    }.get(abi, "x86_64")
    if root_sh("ls %s 2>/dev/null || true" % remote, timeout=15):
        ok("Da co %s (ABI: %s)" % (remote, abi))
        return

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    raw = RUNTIME_DIR / ("frida-server-%s" % version)
    if not raw.is_file() or raw.stat().st_size < 1_000_000:
        url = (
            "https://github.com/frida/frida/releases/download/%s/"
            "frida-server-%s-android-%s.xz" % (version, version, arch)
        )
        note("Dang tai %s" % url)
        packed = Path(tempfile.gettempdir()) / "frida-server-prefetch.xz"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, open(packed, "wb") as dst:
                dst.write(resp.read())
            with lzma.open(packed, "rb") as src, open(raw, "wb") as dst:
                dst.write(src.read())
            ok("Da tai va giai nen (%d bytes)" % raw.stat().st_size)
        except Exception as exc:  # noqa: BLE001
            warn("Tai truoc frida-server that bai (%s); lan chay dau se thu lai" % exc)
            return
    root_sh("rm -f %s" % remote, timeout=15)
    code, out, err = run([ADB, "-s", SERIAL, "push", str(raw), remote], timeout=180)
    if code != 0:
        bad("Day %s that bai: %s" % (remote, err or out))
        return
    root_sh("chmod 755 %s" % remote, timeout=15)
    ok("Da day %s (%s / %s)" % (remote, abi, arch))


def check_dirs():
    head("Thu muc lam viec")
    ok("Thu muc script: %s" % BASE)
    return True


def write_env_local(adb_path):
    if not adb_path:
        return
    try:
        content = (
            "@echo off\n"
            "rem generated by env_check.py - do not edit (ASCII only on purpose)\n"
            'set "ADB_PATH=%s"\n' % adb_path
        )
        with open(ENV_LOCAL, "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(content)
        ok("Da luu %s (cac file .bat se dung lai duong dan adb nay)" % ENV_LOCAL.name)
    except Exception as exc:  # noqa: BLE001
        warn("Ghi _env.local.bat that bai: %s" % exc)


def check_pip_health():
    head("pip")
    code, out, _err = run([sys.executable, "-m", "pip", "--version"], timeout=120)
    if code == 0:
        ok((out.splitlines() or ["pip kha dung"])[0])
        return True
    warn("pip khong kha dung (%s -m ensurepip --upgrade de sua neu can)" % sys.executable)
    return False


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Kiem tra va sua moi truong Pro Trial Stack")
    parser.add_argument("--fix", action="store_true", help="Tu dong sua cac muc ho tro")
    parser.add_argument("--prefetch-frida-server", action="store_true", help="Tai san frida-server len thiet bi")
    parser.add_argument("--skip-device", action="store_true", help="Chi kiem tra tren may tinh, bo qua thiet bi")
    parser.add_argument("--serial", default=None, help="Chi dinh serial hoac so thu tu thiet bi")
    parser.add_argument("--allow-usb", action="store_true", help="Cho phep kiem tra ca may that qua USB")
    args = parser.parse_args(argv)

    print("=" * 64)
    print("  Kiem tra moi truong Pro Trial Stack%s" % (" (che do tu sua)" if args.fix else " (chi kiem tra)"))
    print("=" * 64)

    check_python()
    check_pip_health()
    version = check_frida(args.fix)
    adb_path = find_adb()
    check_dirs()
    check_module()
    write_env_local(adb_path)

    if args.skip_device:
        warn("Da bo qua kiem tra thiet bi (--skip-device)")
    elif adb_path and pick_device(args.fix, args.serial, allow_usb=args.allow_usb):
        has_root = check_root()
        check_packages(has_root)
        if args.prefetch_frida_server:
            if has_root:
                prefetch_frida_server(version)
            else:
                warn("Bo qua day frida-server vi thiet bi chua co root")
        else:
            if has_root and version and not root_sh("ls /data/local/tmp/frida-server-%s 2>/dev/null || true" % version, timeout=20):
                note("Thiet bi chua co frida-server (se tu tai khi chay lan dau)")

    print("\n" + "=" * 64)
    if FAILS:
        print("  Chua dat %d muc:" % len(FAILS))
        for item in FAILS:
            print("   - %s" % item)
        print("\n  Hay xu ly cac muc [X] o tren roi chay lai 00_Kiem_tra_va_sua_moi_truong.bat.")
        return 1
    if WARNS:
        print("  Dat, co %d luu y:" % len(WARNS))
        for item in WARNS:
            print("   - %s" % item)
    print("  Moi truong da san sang! Tiep theo: chay 01_Quet_goi_thu_Pro.bat hoac 02_Ghep_tat_ca_goi_thu_Pro.bat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
