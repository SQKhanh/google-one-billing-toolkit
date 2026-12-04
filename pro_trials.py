#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cong cu quet & ghep tat ca goi dung thu mien phi Google AI Pro (0$ hom nay).

1. Quet danh sach SKU dung thu Google AI Pro con hieu luc tren tai khoan.
2. Chi giu cac offer co giai doan dau mien phi (micros == 0 / US$0.00 hom nay).
3. Sap xep theo thoi han tu ngan den dai.
4. Nap tat ca vao cung 1 bang thanh toan Google Play (chi mo checkout, khong tu bam Dang ky).

Cach dung:
    python pro_trials.py                         # Quet + mo bang thanh toan (khi chi co 1 thiet bi)
    python pro_trials.py --scan                  # Chi quet + kiem tra goi dang co, khong mo checkout
    python pro_trials.py --serial 127.0.0.1:7555 --scan
    python pro_trials.py --list-devices          # Liet ke thiet bi ADB dang online (da gop cong trung)
    python pro_trials.py --cleanup               # Dung frida-server va xoa cache tam
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import adb_device
import billing_bridge

BASE = Path(__file__).resolve().parent

CANDIDATE_SKUS = [
    "g1.2tb.ai.18months_eft",
    "g1.2tb.ai.15months_eft",
    "g1.2tb.ai.12months_eft",
    "g1.2tb.ai.9months_eft",
    "g1.2tb.ai.6months_eft",
    "g1.2tb.ai.4months_eft",
    "g1.2tb.ai.3months_eft",
    "g1.2tb.ai.2months_eft",
    "g1.2tb.ai.1month_eft",
    "g1.2tb.ai.subs_variant",
    "g1.5tb.ai.12months_eft",
    "g1.5tb.ai.6months_eft",
    "g1.30tb.ai.12months_eft",
    "g1.play.2tb.ai",
    "g1.play.2tb.ai.student",
    "g1.play.ai",
    "g1.ai.2tb.12months_eft",
    "g1.ai.5tb.12months_eft",
    "g1.gemini.2tb.12months_eft",
]

_PERIOD_RE = re.compile(r"P(?:(\d+)Y)?(?:(\d+)M)?(?:(\d+)W)?(?:(\d+)D)?")


def period_to_months(period):
    if not period:
        return 0.0
    m = _PERIOD_RE.fullmatch(str(period).strip())
    if not m:
        return 0.0
    years = int(m.group(1) or 0)
    months = int(m.group(2) or 0)
    weeks = int(m.group(3) or 0)
    days = int(m.group(4) or 0)
    return years * 12 + months + weeks * 7 / 30.0 + days / 30.0


def months_label(months):
    if months <= 0:
        return "?"
    if abs(months - round(months)) < 0.01:
        n = int(round(months))
        if n % 12 == 0 and n >= 12:
            return "%d thang (%d nam)" % (n, n // 12)
        return "%d thang" % n
    return "%.1f thang" % months


def list_devices(include_physical=False):
    """Tra ve danh sach serial ADB duy nhat dang online (mac dinh chi lay MuMu/gia lap)."""
    adb = adb_device.find_adb()
    return adb_device.list_devices(adb, include_physical=include_physical)


def describe_devices(include_physical=False):
    """Tra ve danh sach thiet bi kem model va trang thai ROOT."""
    adb = adb_device.find_adb()
    return adb_device.describe_devices(adb, include_physical=include_physical)


def choose_serial(explicit, auto_one_rooted=False, include_physical=False):
    """Chon thiet bi muc tieu: ho tro serial hoac so thu tu; mac dinh bo qua may that USB."""
    try:
        probed = describe_devices(include_physical=include_physical or bool(explicit and not str(explicit).strip().isdigit()))
        devices = [item["serial"] for item in probed]
    except Exception:
        devices = list_devices(include_physical=include_physical)
        probed = [{"serial": s, "model": "", "rooted": True} for s in devices]

    if explicit:
        text = str(explicit).strip()
        if text.isdigit():
            idx = int(text) - 1
            if 0 <= idx < len(devices):
                return devices[idx], devices
            print("[!] So thu tu %s khong hop le (chi co 1..%d)." % (text, len(devices)))
            return None, devices
        if text not in devices:
            print("[!] Thiet bi %s chua online, dang co: %s" % (text, ", ".join(devices) or "(trong)"))
            adb = adb_device.find_adb()
            subprocess.run([adb, "connect", text], capture_output=True, timeout=10, stdin=subprocess.DEVNULL)
            devices = list_devices(include_physical=True)
            if text not in devices:
                return None, devices
        return text, devices

    if len(devices) == 1:
        return devices[0], devices
    if auto_one_rooted:
        rooted = [item["serial"] for item in probed if item.get("rooted")]
        if len(rooted) == 1:
            return rooted[0], devices
    return None, devices


def scan_trials(bridge, candidates):
    print("[1/3] Dang tra %d SKU ung vien..." % len(candidates))
    try:
        offers = bridge.query(candidates)
    except Exception as exc:
        print("      [X] Tra cuu that bai: %s" % exc)
        print("          Nguyen nhan hay gap: mat mang, CH Play chua san sang, hoac ket Frida.")
        return None
    print("      Nhan duoc %d offer" % len(offers))

    trials = []
    seen = set()
    for row in offers:
        prod = row.get("product")
        token = row.get("token")
        if not prod or not token or prod in seen:
            continue
        phases = row.get("phases")
        if not isinstance(phases, list) or not phases:
            continue
        head = phases[0]
        try:
            micros = int(head.get("micros") or -1)
        except (TypeError, ValueError):
            continue
        if micros != 0:
            continue
        period = head.get("period")
        months = period_to_months(period)
        if months <= 0:
            continue
        seen.add(prod)
        trials.append({
            "product": prod,
            "offerId": row.get("id") or "(base)",
            "token": token,
            "period": period,
            "months": months,
        })

    trials.sort(key=lambda x: x["months"])
    return trials


def print_trials(trials):
    if not trials:
        print("      [X] Khong co goi dung thu mien phi nao kha dung tren tai khoan nay.")
        return
    print("\n[2/3] Cac goi dung thu mien phi kha dung (ngan truoc -> dai sau):")
    print("      %-3s %-32s %-18s %s" % ("#", "SKU", "Offer ID", "Thoi han"))
    print("      " + "-" * 72)
    for i, t in enumerate(trials, 1):
        print("      %-3d %-32s %-18s %s" % (i, t["product"], t["offerId"], months_label(t["months"])))
    print("      " + "-" * 72)
    span = trials[-1]["months"]
    print("      Tong %d goi | Dai nhat: %s | Ngan nhat: %s" % (
        len(trials), months_label(span), months_label(trials[0]["months"]),
    ))
    print("      Quyen loi hieu luc toi moc dai nhat ~ %s (khong cong don thoi gian giua cac goi)." % months_label(span))


def print_active_subscriptions(bridge):
    print("\n=== Goi Google One hien co tren thiet bi ===")
    try:
        rows = bridge.verify()
    except Exception as exc:
        print("   [!] Khong doc duoc library.db: %s" % exc)
        return
    if not rows:
        print("   [OK] Khong co goi Google One dang hoat dong (tai khoan sach).")
        return
    for row in sorted(rows, key=lambda item: int(item.get("purchaseTime") or 0), reverse=True):
        token = row.get("purchaseToken") or ""
        print("   [!] products=%s | token=%s... | state=%s" % (
            ",".join(row.get("products") or []), token[:12], row.get("purchaseState"),
        ))
    print("   [!] Tai khoan dang co goi Google One hoat dong; hay huy & cho het han truoc khi ghep dung thu moi.")


def launch_stack(bridge, trials):
    if not trials:
        print("[X] Khong co goi dung thu nao de mo.")
        return False
    items = [
        {"product": t["product"], "offerToken": t["token"], "keep": False}
        for t in trials
    ]
    msg = {
        "action": "launch",
        "stage": "stack-trials",
        "oldToken": "",
        "items": items,
        "expectedProducts": [t["product"] for t in trials],
    }
    print("\n[3/3] Dang mo bang thanh toan Play cho %d goi dung thu..." % len(items))
    try:
        res = bridge.launch(msg)
    except Exception as exc:
        print("      [X] Mo bang thanh toan that bai: %s" % exc)
        print("          Kiem tra mang, CH Play co dang xu ly don khac hoac cache Play bi loi khong.")
        return False
    if res and res.get("code", 0) != 0:
        print("      [X] Play tu choi mo thanh toan (code=%s): %s" % (res.get("code"), res.get("message", "")))
        return False
    print("      [OK] Da mo bang thanh toan thanh cong.")
    return True


def run_cleanup():
    print("=" * 64)
    print("  99 Don dep & Tat Frida")
    print("=" * 64)
    adb_device.ADB = adb_device.find_adb()
    serials = adb_device.list_devices(adb_device.ADB)
    if not serials:
        print("  [!] Khong co thiet bi online, chi don cache tren may tinh.")
    for serial in serials:
        adb_device.SERIAL = serial
        print("  Thiet bi: %s" % serial)
        adb_device.kill_frida_processes()
        try:
            adb_device.root_sh("rm -f /data/local/tmp/pro_library_live.db /data/local/tmp/plan_a_library_live.db", timeout=30)
        except Exception:
            pass
        print("      [OK] Da dung tien trinh frida va xoa db tam")

    for path in (BASE / "__pycache__", BASE / "tests" / "__pycache__"):
        shutil.rmtree(path, ignore_errors=True)
    tmp_db = Path(tempfile.gettempdir()) / "pro_library_live.db"
    if tmp_db.exists():
        tmp_db.unlink()
    print("  [OK] Da xoa __pycache__ va cache tam (giu nguyen .runtime).")
    return 0


def main(argv=None):
    billing_bridge.configure_console()
    ap = argparse.ArgumentParser(description="Quet & ghep tat ca goi dung thu Google AI Pro ($0.00 hom nay)")
    ap.add_argument("--serial", default=None, help="Serial ADB hoac so thu tu (vd: 127.0.0.1:7555 hoac 1)")
    ap.add_argument("--scan", action="store_true", help="Chi quet & xem goi hien tai, khong mo thanh toan")
    ap.add_argument("--list-devices", action="store_true", help="Liet ke thiet bi ADB dang online")
    ap.add_argument("--auto-one-rooted", action="store_true", help="Tu chon neu chi co dung 1 gia lap da ROOT")
    ap.add_argument("--allow-usb", action="store_true", help="Hien ca may that qua USB (mac dinh bo qua)")
    ap.add_argument("--skus", default=None, help="Danh sach SKU tuy chinh, cach nhau boi dau phay")
    ap.add_argument("--cleanup", action="store_true", help="Dung frida-server va xoa cache tam")
    args = ap.parse_args(argv)

    if args.cleanup:
        return run_cleanup()

    if args.list_devices:
        devs = describe_devices(include_physical=args.allow_usb)
        if devs:
            print("Thiet bi MuMu/gia lap dang online:")
            for idx, item in enumerate(devs, 1):
                tag = "ROOT" if item["rooted"] else "chua root"
                print("  [%d] %-20s (%s, %s)" % (idx, item["serial"], item["model"], tag))
        else:
            diag = adb_device.diagnose_emulator_status(adb_device.find_adb())
            if diag["mumu_running"] or diag["emulator_offline"]:
                mumu_desc = ", ".join("%s (%s)" % (i["name"], i["target"]) for i in diag["mumu_running"]) or "(MuMu)"
                off_desc = ", ".join("%s=%s" % pair for pair in diag["emulator_offline"]) or "offline"
                print("MuMu dang chay nhung ADB bi offline: %s | %s" % (mumu_desc, off_desc))
            else:
                print("Chua co MuMu/gia lap nao dang chay (da bo qua dien thoai USB).")
        return 0

    serial, devices = choose_serial(args.serial, auto_one_rooted=args.auto_one_rooted, include_physical=args.allow_usb)
    if not serial:
        if not devices:
            diag = adb_device.diagnose_emulator_status(adb_device.find_adb())
            if diag["mumu_running"] or diag["emulator_offline"]:
                mumu_desc = ", ".join("%s (%s)" % (i["name"], i["target"]) for i in diag["mumu_running"]) or "(MuMu)"
                off_desc = ", ".join("%s=%s" % pair for pair in diag["emulator_offline"]) or "offline"
                print("[X] MuMu dang chay nhung ADB chua san sang (%s | trang thai: %s)." % (mumu_desc, off_desc))
                print("    Hay khoi dong lai may ao MuMu (hoac bat USB Debugging trong MuMu) roi thu lai.")
            else:
                print("[X] Khong thay MuMu/gia lap nao online (da bo qua dien thoai USB). Hay mo MuMu truoc.")
        else:
            print("[X] Dang co nhieu MuMu/gia lap online, hay chon dung --serial de tranh ban nham nick:")
            for idx, d in enumerate(devices, 1):
                print("      [%d] %s" % (idx, d))
            print("    Vi du: python pro_trials.py --serial %s" % devices[0])
        return 1

    print("Thiet bi dang chon: %s\n" % serial)

    candidates = CANDIDATE_SKUS
    if args.skus:
        candidates = [s.strip() for s in args.skus.split(",") if s.strip()]

    try:
        with billing_bridge.FridaBridge(serial=serial) as bridge:
            trials = scan_trials(bridge, candidates)
            if trials is None:
                return 1
            print_trials(trials)
            if args.scan:
                print_active_subscriptions(bridge)
                print("\n(Che do --scan: chi quet, khong mo bang thanh toan)")
                return 0
            if not trials:
                return 1
            ok = launch_stack(bridge, trials)
            if ok:
                time.sleep(1.5)
                print(
                    "\n---------------------------------------------------------------\n"
                    "Kiem tra ky tren man hinh thiet bi truoc khi bam:\n\n"
                    "  - Tieu de dang: Google AI Pro (5 TB) + N goi khac\n"
                    "  - So tien hom nay PHAI la US$0.00 (hoac 0d)\n"
                    "  - Dong 'va N goi khac' la Play thu gon hien thi, van du cac goi\n\n"
                    "Neu dung het, thao tac bang tay:\n"
                    "  1. Bam [Dang ky / Subscribe]\n"
                    "  2. Hien trang xac nhan cuoi -> Bam [Dang ky / Subscribe] them lan nua\n"
                    "  3. Cho 'Dang xu ly' xong han — TUYET DOI khong ngat mang trong ~15 giay nay\n\n"
                    "Luu y: moi goi co ngay gia han rieng; nho vao CH Play -> Goi dang ky\n"
                    "huy gia han tung goi truoc ngay het han neu khong muon bi tru tien.\n"
                    "---------------------------------------------------------------"
                )
            return 0 if ok else 1
    except Exception as exc:
        print("\n[X] Loi thuc thi: %s" % exc)
        print("    Neu loi ket noi Frida, chay 99_Don_dep_tat_Frida.bat hoac mo lai Google One roi thu lai.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
