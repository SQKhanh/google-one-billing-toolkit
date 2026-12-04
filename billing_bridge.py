#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cau noi Frida + Google Play Billing 9.1.0 dung cho Pro Free Trial Stack.

Chi tra cuu ProductDetails va goi launchBillingFlow de mo bang thanh toan Play,
tuyet doi khong tu dong xac nhan mua.
"""

import json
import re
import sqlite3
import sys
import tempfile
import threading
from pathlib import Path

DEFAULT_BILLING_MODULE = "/data/local/tmp/module_910.apk"
DEFAULT_BILLING_MODULE_SOURCE = str(
    Path(__file__).resolve().parent / "modules" / "module_910.apk"
)


class StateError(RuntimeError):
    """Loi trang thai ket noi Frida, thiet bi hoac Billing module."""


def configure_console():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


FRIDA_JS = r'''// Frida bridge: Billing 9.1.0 multi-item query & launchBillingFlow (no auto-confirm).
var dexLoader = null, ctxRef = null, clientRef = null;
var pdMap = {}, billingReady = false, pending = [];
var KEEP_EXISTING = 6;
function L(value) { Java.classFactory.loader = value; }
function S(value) { send(value); }

function getActivity() {
  L(null);
  try {
    var AT = Java.use("android.app.ActivityThread");
    var Activity = Java.use("android.app.Activity");
    var activities = AT.currentActivityThread().mActivities.value;
    var iterator = activities.values().iterator();
    while (iterator.hasNext()) {
      var record = iterator.next();
      var field = record.getClass().getDeclaredField("activity");
      field.setAccessible(true);
      var activity = Java.cast(field.get(record), Activity);
      if (!activity.isFinishing() && !activity.isDestroyed()) return activity;
    }
  } catch (e) { S({ev: "error", where: "getActivity", message: String(e)}); }
  return null;
}

function queryProducts(products) {
  L(dexLoader);
  var Product = Java.use("com.android.billingclient.api.QueryProductDetailsParams$Product");
  var Params = Java.use("com.android.billingclient.api.QueryProductDetailsParams");
  var Listener = Java.use("com.android.billingclient.api.ProductDetailsResponseListener");
  var callback = Java.registerClass({
    name: "pt.Q" + Date.now(), implements: [Listener], methods: {
      onProductDetailsResponse: function(result, detailsOrResult, maybeList) {
        try {
          L(dexLoader);
          var list = maybeList || (detailsOrResult && detailsOrResult.getProductDetailsList
            ? detailsOrResult.getProductDetailsList() : detailsOrResult);
          var code = result.getResponseCode();
          if (code !== 0) {
            S({ev: "error", where: "queryProducts", code: code,
               message: String(result.getDebugMessage() || "")});
            return;
          }
          var PD = Java.use("com.android.billingclient.api.ProductDetails");
          var Offer = Java.use("com.android.billingclient.api.ProductDetails$SubscriptionOfferDetails");
          var Phase = Java.use("com.android.billingclient.api.ProductDetails$PricingPhase");
          var rows = [];
          pdMap = {};
          for (var i = 0; list && i < list.size(); i++) {
            var pd = Java.cast(list.get(i), PD);
            var productId = String(pd.getProductId());
            pdMap[productId] = pd;
            var offers = pd.getSubscriptionOfferDetails();
            if (!offers) continue;
            for (var j = 0; j < offers.size(); j++) {
              var offer = Java.cast(offers.get(j), Offer);
              var phaseList = offer.getPricingPhases().getPricingPhaseList();
              var phases = [];
              for (var k = 0; k < phaseList.size(); k++) {
                var phase = Java.cast(phaseList.get(k), Phase);
                phases.push({
                  micros: String(phase.getPriceAmountMicros()),
                  period: String(phase.getBillingPeriod()),
                  cycles: phase.getBillingCycleCount(),
                  formatted: String(phase.getFormattedPrice())
                });
              }
              rows.push({
                product: productId,
                id: String(offer.getOfferId()),
                token: String(offer.getOfferToken()),
                title: String(pd.getTitle()),
                phases: phases
              });
            }
          }
          S({ev: "offers", rows: rows});
        } catch (e) { S({ev: "error", where: "onProductDetails", message: String(e)}); }
      }
    }
  });
  var requested = Java.use("java.util.ArrayList").$new();
  for (var i = 0; i < products.length; i++) {
    requested.add(Product.newBuilder().setProductId(products[i]).setProductType("subs").build());
  }
  clientRef.queryProductDetailsAsync(Params.newBuilder().setProductList(requested).build(), callback.$new());
}

function launch(message) {
  S({ev: "launch_stage", detail: "begin"});
  L(dexLoader);
  var PDP = Java.use("com.android.billingclient.api.BillingFlowParams$ProductDetailsParams");
  var BFP = Java.use("com.android.billingclient.api.BillingFlowParams");
  var list = Java.use("java.util.ArrayList").$new();
  for (var i = 0; i < message.items.length; i++) {
    var item = message.items[i];
    var pd = pdMap[item.product];
    if (!pd) throw new Error("ProductDetails not loaded: " + item.product);
    if (!item.offerToken) throw new Error("Missing offerToken: " + item.product);
    var builder = PDP.newBuilder().setProductDetails(pd).setOfferToken(item.offerToken);
    list.add(builder.build());
  }
  var flow = BFP.newBuilder().setProductDetailsParamsList(list);
  S({ev: "launch_stage", detail: "params_built", items: message.items.length});
  var params = flow.build();
  var activity = getActivity();
  if (!activity) { S({ev: "error", where: "launch", message: "No active Activity found"}); return; }
  L(null);
  var Handler = Java.use("android.os.Handler"), Looper = Java.use("android.os.Looper");
  var Runnable = Java.use("java.lang.Runnable");
  var runner = Java.registerClass({
    name: "pt.R" + Date.now(), implements: [Runnable], methods: {
      run: function() {
        try {
          L(dexLoader);
          var Activity = Java.use("android.app.Activity");
          var result = clientRef.launchBillingFlow(Java.cast(activity, Activity), params);
          S({ev: "launched", stage: message.stage, code: result.getResponseCode(),
             message: String(result.getDebugMessage() || "")});
        } catch (e) { S({ev: "error", where: "launchBillingFlow", message: String(e)}); }
      }
    }
  });
  Handler.$new(Looper.getMainLooper()).post(runner.$new());
}

function handle(message) {
  try {
    if (message.action === "query") queryProducts(message.products || []);
    else if (message.action === "launch") launch(message);
  } catch (e) { S({ev: "error", where: String(message.action || "command"), message: String(e)}); }
}

function commandHandler(message) {
  if (!billingReady) pending.push(message);
  else handle(message);
  recv("command", commandHandler);
}
recv("command", commandHandler);

function boot() {
  Java.perform(function() {
    try {
      L(null);
      ctxRef = Java.use("android.app.ActivityThread").currentApplication().getApplicationContext();
      var Dex = Java.use("dalvik.system.DexClassLoader");
      dexLoader = Dex.$new("/data/local/tmp/module_910.apk",
        ctxRef.getCodeCacheDir().getAbsolutePath(), null, ctxRef.getClassLoader());
      L(dexLoader);
      var BillingClient = Java.use("com.android.billingclient.api.BillingClient");
      var PurchaseListener = Java.use("com.android.billingclient.api.PurchasesUpdatedListener");
      var listener = Java.registerClass({
        name: "pt.L" + Date.now(), implements: [PurchaseListener], methods: {
          onPurchasesUpdated: function(result, purchases) {
            S({ev: "purchase_cb", code: result.getResponseCode(),
               message: String(result.getDebugMessage() || "")});
          }
        }
      });
      var builder = BillingClient.newBuilder(ctxRef).setListener(listener.$new());
      try {
        var Pending = Java.use("com.android.billingclient.api.PendingPurchasesParams");
        builder.enablePendingPurchases(Pending.newBuilder().enableOneTimeProducts().build());
      } catch (_) {
        try { builder.enablePendingPurchases(); } catch (_) {}
      }
      clientRef = builder.build();
      var StateListener = Java.use("com.android.billingclient.api.BillingClientStateListener");
      var stateListener = Java.registerClass({
        name: "pt.S" + Date.now(), implements: [StateListener], methods: {
          onBillingSetupFinished: function(result) {
            var code = result.getResponseCode();
            if (code !== 0) {
              S({ev: "error", where: "billingSetup", code: code,
                 message: String(result.getDebugMessage() || "")});
              return;
            }
            billingReady = true;
            S({ev: "ready"});
            for (var i = 0; i < pending.length; i++) handle(pending[i]);
            pending = [];
          },
          onBillingServiceDisconnected: function() { billingReady = false; S({ev: "disconnected"}); }
        }
      });
      clientRef.startConnection(stateListener.$new());
    } catch (e) { S({ev: "error", where: "boot", message: String(e)}); }
  });
}

var tries = 0;
var timer = setInterval(function() {
  try {
    L(null);
    var app = Java.use("android.app.ActivityThread").currentApplication();
    tries++;
    if (app || tries > 10) { clearInterval(timer); boot(); }
  } catch (_) {
    tries++;
    if (tries > 10) { clearInterval(timer); boot(); }
  }
}, 400);
setInterval(function() {}, 1000);
rpc.exports = {
  end: function() {
    try {
      Java.perform(function() {
        L(dexLoader);
        if (clientRef) clientRef.endConnection();
      });
    } catch (_) {}
  }
};
'''


def library_row_to_purchase(raw, doc_id=""):
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    token = data.get("purchaseToken") or ""
    products = data.get("productIds") or []
    if not products and doc_id and doc_id.startswith("subs:"):
        parts = doc_id.split(":", 2)
        if len(parts) == 3 and parts[2]:
            products = [parts[2]]
    if not token or not products:
        return None
    return {
        "products": products,
        "purchaseToken": token,
        "purchaseTime": data.get("purchaseTime", 0),
        "purchaseState": 1 if data.get("purchaseState") == 0 else 0,
        "orderId": data.get("orderId", ""),
    }


def _active_play_accounts(device):
    """Doc nick Google dang dang nhap de tranh doc nham don cu trong library.db."""
    active = set()
    try:
        acc_out = device.sh("shell", "dumpsys account | grep 'type=com.google' || true", timeout=15)
        for m in re.finditer(r"Account\s*\{name=([^,\s}]+),\s*type=com\.google", acc_out):
            active.add(m.group(1).strip().lower())
    except Exception:
        pass
    pref_cur = ""
    try:
        runner = getattr(device, "root_sh", None)
        if runner:
            xml = runner(
                "cat /data/data/com.android.vending/shared_prefs/startup_optimization.xml 2>/dev/null || true",
                timeout=10,
            )
            m = re.search(r'<string\s+name="current_account"\s*>([^<]+)</string>', xml)
            if m:
                pref_cur = m.group(1).strip().lower()
    except Exception:
        pass
    return active, pref_cur


def query_library_purchases(device):
    """Doc truc tiep Play library.db qua root de kiem tra tai khoan co goi Google One nao chua."""
    remote = "/data/local/tmp/pro_library_live.db"
    local = Path(tempfile.gettempdir()) / "pro_library_live.db"
    cmd = "cp /data/data/com.android.vending/databases/library.db %s 2>/dev/null && chmod 666 %s" % (
        remote,
        remote,
    )
    if hasattr(device, "root_sh"):
        device.root_sh(cmd)
    else:
        device.sh("shell", cmd)
    device.sh("pull", remote, str(local), check=True)
    active_accs, pref_cur = _active_play_accounts(device)
    con = sqlite3.connect(str(local))
    try:
        raw_rows = con.execute(
            "select account, doc_id, inapp_purchase_data from ownership where doc_id like '%g1.%'"
        ).fetchall()
    finally:
        con.close()
    rows = []
    for account, doc_id, raw in raw_rows:
        acc_l = (account or "").strip().lower()
        if pref_cur and (not active_accs or pref_cur in active_accs) and acc_l != pref_cur:
            continue
        if active_accs and acc_l and acc_l not in active_accs:
            continue
        parsed = library_row_to_purchase(raw, doc_id=doc_id or "")
        if parsed:
            rows.append(parsed)
    return rows


def ensure_billing_module(device_module, remote_path, local_source):
    """Day module APK Billing 9.1.0 tu may tinh len thiet bi."""
    if not local_source:
        raise StateError("Bat buoc phai truyen duong dan file APK Billing 9.1.0")
    source = Path(local_source)
    if not source.is_file():
        raise StateError("Khong tim thay file APK Billing cuc bo: %s" % source)
    if hasattr(device_module, "root_sh"):
        device_module.root_sh("rm -f %s" % remote_path, timeout=15)
    device_module.sh("push", str(source), remote_path, timeout=120, check=True)
    if hasattr(device_module, "root_sh"):
        device_module.root_sh("chmod 644 %s" % remote_path, timeout=15)


class FridaBridge:
    def __init__(
        self,
        serial=None,
        timeout=90,
        frida_port=27042,
        billing_module=DEFAULT_BILLING_MODULE,
        billing_module_source=DEFAULT_BILLING_MODULE_SOURCE,
    ):
        self.serial = serial
        self.timeout = timeout
        self.frida_port = frida_port
        self.billing_module = billing_module
        self.billing_module_source = billing_module_source
        self.events = {}
        self.payloads = {}
        self.session = None
        self.script = None
        self.device = None

    def __enter__(self):
        import frida
        import adb_device as device

        self.device = device
        device.ADB = device.find_adb()
        device.pick_device(self.serial)
        device.ensure_root()
        device.stop_frida_server()
        device.ensure_vending()
        pid = device.launch_app()
        if not pid:
            raise StateError("Khong khoi dong duoc tien trinh Google One")
        try:
            device.ensure_frida_server(self.frida_port)
            ensure_billing_module(device, self.billing_module, self.billing_module_source)
            device.sh("forward", "tcp:%d" % self.frida_port, "tcp:%d" % self.frida_port)
            remote = frida.get_device_manager().add_remote_device("127.0.0.1:%d" % self.frida_port)
            self.session = remote.attach(pid)
            source = FRIDA_JS.replace(DEFAULT_BILLING_MODULE, self.billing_module)
            self.script = self.session.create_script(source)
            self.script.on("message", self._on_message)
            self.script.load()
            self._wait("ready")
            return self
        except Exception:
            device.stop_frida_server()
            raise

    def __exit__(self, exc_type, exc_value, traceback):
        if self.script:
            try:
                self.script.exports_sync.end()
            except Exception:
                pass
            try:
                self.script.unload()
            except Exception:
                pass
        if self.session:
            try:
                self.session.detach()
            except Exception:
                pass
        if self.device:
            try:
                self.device.stop_frida_server()
            except Exception:
                pass

    def _on_message(self, message, _data):
        if message.get("type") != "send":
            payload = {"ev": "error", "where": "frida", "message": str(message)}
        else:
            payload = message.get("payload") or {}
        event = payload.get("ev", "")
        if not event:
            return
        if event == "launch_stage":
            print("   [launch] %s" % payload, flush=True)
        self.payloads[event] = payload
        if event in self.events:
            self.events[event].set()
        if event == "error":
            for waiter in self.events.values():
                waiter.set()

    def _wait(self, event):
        if event not in self.payloads and "error" not in self.payloads:
            waiter = self.events.setdefault(event, threading.Event())
            if not waiter.wait(self.timeout):
                raise StateError("Qua thoi gian cho su kien Frida: %s" % event)
        if "error" in self.payloads:
            error = self.payloads.pop("error")
            raise StateError("%s: %s" % (error.get("where", "Frida"), error.get("message", error)))
        return self.payloads.get(event) or {}

    def query(self, products):
        self.events.setdefault("offers", threading.Event()).clear()
        self.payloads.pop("offers", None)
        self.payloads.pop("error", None)
        self.script.post({"type": "command", "action": "query", "products": products})
        return list(self._wait("offers").get("rows") or [])

    def launch(self, message):
        self.events.setdefault("launched", threading.Event()).clear()
        self.payloads.pop("launched", None)
        self.payloads.pop("error", None)
        self.script.post({"type": "command", **message})
        return self._wait("launched")

    def verify(self):
        if not self.device:
            raise StateError("Chua ket noi toi thiet bi")
        return query_library_purchases(self.device)
