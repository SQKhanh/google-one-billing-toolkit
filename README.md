# Latest 2-Year Google AI Pro Script

> The last train for Google freebies — Ultra is gone, and only **Pro** is left now.

Follow this guide to claim a **2-year Google AI Pro (Google Gemini Pro / 5 TB)** subscription for **$0**:

## Tutorial

1. **Set up MuMu Player**
   - Download **MuMu Player**.
   - In Emulator Settings / Developer Options, enable **Root Permission** and **ADB Debugging** *(see Screenshot 1)*.

2. **Install & Verify Environment**
   - Download/extract this script folder (or clone this repository).
   - Run **`Install_Environment.bat`** to install the required dependencies (`Python 3.10–3.13`, `frida==16.5.9`, `adb`).
   - Launch **MuMu Player**, then run **`0_Check_Environment.bat`** and make sure all environment checks pass.

3. **Prepare Google Play & Google One on MuMu**
   - Install Google Services if your emulator does not have them yet (via Google Installer).
   - Sign in to **Google Play Store** with the account you want to activate the Pro subscription on (make sure a valid payment method is added).
   - Download and install **Google One** from Google Play Store.
   - *Tip:* Keep only the single target Google account signed in on the emulator, and **do not close the Google Play Store tab** on MuMu while running the scripts.

4. **Run Steps 1 → 2 → 3 in Order**
   - First run **`2_Step1_Pro_12Months.bat`** → verify the Google Play sheet shows **12-month free trial ($0 today)** and confirm manually.
   - Check Google Play Subscriptions to confirm renewal shifted +12 months, then run **`3_Step2_Pro_Add6Months.bat`** (+6 months → 18 months).
   - Run **`4_Step3_Pro_Add6Months.bat`** (+6 months → **2 years / 24 months total**).

At this point you have a **2-year Google Gemini Pro (Google AI Pro) membership for $0**.

> **Can't do it manually?** Just pass this folder to an AI coding assistant and let it guide or run the steps for you.

---

## Script Reference

| File | Purpose |
|---|---|
| `Install_Environment.bat` | One-click setup (`frida==16.5.9`, `adb`, MuMu check) |
| `0_Check_Environment.bat` | Verify ADB, `su` root, `frida-server`, billing module, and Play Store |
| `1_List_Offers.bat` | List available Pro 5 TB offers without opening checkout (safe, read-only) |
| `2_Step1_Pro_12Months.bat` | Step 1: Claim 12-month free trial |
| `3_Step2_Pro_Add6Months.bat` | Step 2: Stack +6 months (`CHARGE_FULL_PRICE` upgrade) |
| `4_Step3_Pro_Add6Months.bat` | Step 3: Stack another +6 months (24 months total) |
| `5_Backup_Pro_Add6Months.bat` | Optional backup +6 months (`6months-eft-ss-2026`) after Steps 1–3 |

> **Note:** Remember to cancel auto-renewal in Google Play before the trial ends if you do not want to be billed afterward.
