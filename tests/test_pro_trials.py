import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import billing_bridge as bb
import pro_trials as pt


def _offer(product, token, micros, period, offer_id="trial"):
    return {
        "product": product,
        "id": offer_id,
        "token": token,
        "phases": [
            {"micros": str(micros), "period": period},
            {"micros": "19990000", "period": "P1M"},
        ],
    }


class FakeBridge:
    def __init__(self, offers=None, launch_code=0):
        self.offers = list(offers or [])
        self.launch_code = launch_code
        self.launched = []

    def query(self, _candidates):
        return list(self.offers)

    def launch(self, msg):
        self.launched.append(msg)
        return {"ev": "launched", "code": self.launch_code, "message": ""}


class FakeDevice:
    MODULE_REMOTE = "/data/local/tmp/module_910.apk"

    def __init__(self):
        self.pushes = []

    def sh(self, *args, **kwargs):
        self.pushes.append((args, kwargs))
        return ""


class ProTrialsTests(unittest.TestCase):
    def test_period_to_months_and_labels(self):
        self.assertAlmostEqual(pt.period_to_months("P1Y"), 12.0)
        self.assertAlmostEqual(pt.period_to_months("P6M"), 6.0)
        self.assertAlmostEqual(pt.period_to_months("P1Y6M"), 18.0)
        self.assertEqual(pt.period_to_months("invalid"), 0.0)
        self.assertEqual(pt.months_label(12.0), "12 thang (1 nam)")
        self.assertEqual(pt.months_label(6.0), "6 thang")

    def test_scan_trials_filters_zero_micros_dedupes_and_sorts(self):
        offers = [
            _offer("g1.play.2tb.ai.student", "tok-12m", 0, "P1Y"),
            _offer("g1.2tb.ai.subs_variant", "tok-paid", 489000000000, "P1M", "null"),
            _offer("g1.2tb.ai.2months_eft", "tok-2m", 0, "P2M"),
            _offer("g1.2tb.ai.2months_eft", "tok-2m-dup", 0, "P3M"),
            _offer("g1.2tb.ai.6months_eft", "tok-6m", 0, "P6M"),
        ]
        trials = pt.scan_trials(FakeBridge(offers), ["a", "b"])
        self.assertEqual(
            [t["product"] for t in trials],
            ["g1.2tb.ai.2months_eft", "g1.2tb.ai.6months_eft", "g1.play.2tb.ai.student"],
        )
        self.assertEqual([t["token"] for t in trials], ["tok-2m", "tok-6m", "tok-12m"])

    def test_launch_stack_builds_keep_false_items_and_checks_code(self):
        trials = [
            {"product": "g1.2tb.ai.2months_eft", "token": "t1", "months": 2.0},
            {"product": "g1.play.2tb.ai.student", "token": "t2", "months": 12.0},
        ]
        ok_bridge = FakeBridge(launch_code=0)
        self.assertTrue(pt.launch_stack(ok_bridge, trials))
        msg = ok_bridge.launched[0]
        self.assertEqual(msg["oldToken"], "")
        self.assertEqual(msg["items"], [
            {"product": "g1.2tb.ai.2months_eft", "offerToken": "t1", "keep": False},
            {"product": "g1.play.2tb.ai.student", "offerToken": "t2", "keep": False},
        ])

        bad_bridge = FakeBridge(launch_code=5)
        self.assertFalse(pt.launch_stack(bad_bridge, trials))

    def test_choose_serial_safety_rules(self):
        with patch.object(pt, "describe_devices", return_value=[{"serial": "127.0.0.1:7555", "model": "MuMu", "rooted": True}]):
            serial, devs = pt.choose_serial(None)
            self.assertEqual(serial, "127.0.0.1:7555")
            self.assertEqual(devs, ["127.0.0.1:7555"])

        with patch.object(
            pt,
            "describe_devices",
            return_value=[
                {"serial": "127.0.0.1:7555", "model": "MuMu", "rooted": True},
                {"serial": "10AF8M38UH004CQ", "model": "Vivo", "rooted": False},
            ],
        ):
            serial, _ = pt.choose_serial(None)
            self.assertIsNone(serial)
            auto_rooted, _ = pt.choose_serial(None, auto_one_rooted=True)
            self.assertEqual(auto_rooted, "127.0.0.1:7555")
            by_idx, _ = pt.choose_serial("2")
            self.assertEqual(by_idx, "10AF8M38UH004CQ")

        with patch.object(
            pt,
            "describe_devices",
            return_value=[
                {"serial": "127.0.0.1:7555", "model": "MuMu1", "rooted": True},
                {"serial": "127.0.0.1:16448", "model": "MuMu2", "rooted": True},
            ],
        ):
            serial, devs = pt.choose_serial(None, auto_one_rooted=True)
            self.assertIsNone(serial)
            self.assertEqual(len(devs), 2)
            explicit, _ = pt.choose_serial("127.0.0.1:16448")
            self.assertEqual(explicit, "127.0.0.1:16448")

    def test_describe_devices_deduplicates_mumu_ports_and_emulator_alias(self):
        fake_stdout = (
            "List of devices attached\n"
            "10AF8M38UH004CQ\tdevice\n"
            "127.0.0.1:7555\tdevice\n"
            "127.0.0.1:16416\tdevice\n"
            "emulator-5556\tdevice\n"
        )
        probes = {
            "10AF8M38UH004CQ": {"serial": "10AF8M38UH004CQ", "model": "V2507A", "android_id": "phone1", "rooted": False, "adbd_root": False, "is_tcp": False, "is_emu_alias": False, "is_emulator": False},
            "127.0.0.1:7555": {"serial": "127.0.0.1:7555", "model": "SM_F741N", "android_id": "emu1", "rooted": True, "adbd_root": True, "is_tcp": True, "is_emu_alias": False, "is_emulator": True},
            "127.0.0.1:16416": {"serial": "127.0.0.1:16416", "model": "SM_F741N", "android_id": "emu1", "rooted": True, "adbd_root": True, "is_tcp": True, "is_emu_alias": False, "is_emulator": True},
            "emulator-5556": {"serial": "emulator-5556", "model": "SM_F741N", "android_id": "emu1", "rooted": False, "adbd_root": False, "is_tcp": False, "is_emu_alias": True, "is_emulator": True},
        }

        class FakeProc:
            def __init__(self, stdout=""):
                self.stdout = stdout

        with patch("adb_device.subprocess.run", return_value=FakeProc(fake_stdout)):
            with patch("adb_device._mumu_active_instances", return_value=[{"name": "Android Device-1", "target": "127.0.0.1:16416"}]):
                with patch("adb_device._probe_serial", side_effect=lambda _exe, s: probes.get(s)):
                    emu_only = pt.adb_device.describe_devices("adb.exe")
                    all_devs = pt.adb_device.describe_devices("adb.exe", include_physical=True)
        self.assertEqual(len(emu_only), 1)
        self.assertIn(emu_only[0]["serial"], ("127.0.0.1:7555", "127.0.0.1:16416"))
        self.assertEqual(len(all_devs), 2)
        self.assertEqual(all_devs[1]["serial"], "10AF8M38UH004CQ")

    def test_probe_serial_handles_empty_qemu_and_empty_sections(self):
        class FakeProc:
            def __init__(self, stdout=""):
                self.returncode = 0
                self.stdout = stdout

        stdout = (
            "uid=2000(shell) gid=2000(shell)\n"
            "__MOD__\n\n"
            "__QEMU__\n\n"
            "__AID__\n\n"
            "__SU__\nuid=0(root) gid=0(root)\n"
        )
        with patch("adb_device.subprocess.run", return_value=FakeProc(stdout)):
            info = pt.adb_device._probe_serial("adb.exe", "127.0.0.1:16416")
        self.assertEqual(info["model"], "Android")
        self.assertEqual(info["android_id"], "")
        self.assertTrue(info["rooted"])
        self.assertTrue(info["is_emulator"])

    def test_frida_event_arriving_before_wait_is_not_lost(self):
        bridge = bb.FridaBridge(timeout=0)
        bridge._on_message({"type": "send", "payload": {"ev": "ready"}}, None)
        payload = bridge._wait("ready")
        self.assertEqual(payload["ev"], "ready")

    def test_billing_module_requires_local_apk_and_pushes_it(self):
        device = FakeDevice()
        with self.assertRaises(bb.StateError):
            bb.ensure_billing_module(device, device.MODULE_REMOTE, "")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "module_910.apk"
            source.write_bytes(b"apk")
            bb.ensure_billing_module(device, device.MODULE_REMOTE, str(source))
            self.assertEqual(device.pushes, [
                (("push", str(source), device.MODULE_REMOTE), {"timeout": 120, "check": True}),
            ])
        with self.assertRaises(bb.StateError):
            bb.ensure_billing_module(device, device.MODULE_REMOTE, "missing.apk")

    def test_library_row_to_purchase_maps_multi_and_single_sku(self):
        raw = json.dumps({
            "productIds": ["g1.2tb.ai.2months_eft", "g1.play.2tb.ai.student"],
            "purchaseToken": "db-token",
            "purchaseTime": 123456,
            "purchaseState": 0,
            "orderId": "SOP.multi",
        })
        self.assertEqual(bb.library_row_to_purchase(raw), {
            "products": ["g1.2tb.ai.2months_eft", "g1.play.2tb.ai.student"],
            "purchaseToken": "db-token",
            "purchaseTime": 123456,
            "purchaseState": 1,
            "orderId": "SOP.multi",
        })
        single_raw = json.dumps({
            "purchaseToken": "single-token",
            "purchaseTime": 789,
            "purchaseState": 0,
            "orderId": "SOP.single",
        })
        self.assertEqual(
            bb.library_row_to_purchase(single_raw, doc_id="subs:com.google.android.apps.subscriptions.red:g1.play.2tb.ai"),
            {
                "products": ["g1.play.2tb.ai"],
                "purchaseToken": "single-token",
                "purchaseTime": 789,
                "purchaseState": 1,
                "orderId": "SOP.single",
            },
        )


if __name__ == "__main__":
    unittest.main()
