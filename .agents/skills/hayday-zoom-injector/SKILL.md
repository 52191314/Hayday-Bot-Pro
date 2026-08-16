---
name: hayday-zoom-injector
description: >-
  Automated tool and runbook to extract, modify, and inject custom zoom levels, view distances,
  and synchronized fingerprint.json hashes into Supercell's Hay Day client on Android emulators.
---

# Hay Day Zoom Injector Skill

Use this skill whenever Hay Day updates to a new version (e.g., 1.72.x -> 1.73.x) or when `premium.exe` requires updated camera zoom overrides (`MinZoom`, `DefaultZoom`, `MaxZoom`).

---

## 1. When to Use This Skill

* **After a Game Update:** Hay Day updates wipe or update `fingerprint.json` and change CSV schemas.
* **Black Screen / Zoom Reversion:** When `game_config.csv` is rejected by Supercell's dynamic asset validator.
* **New Emulator Setup:** Initializing `injecthacks/` and the emulator's `/update/` directory.

---

## 2. Automated Runbook

### Step 1: Run the Universal Zoom Injector Tool
Point the tool to the new game APK or APKM bundle and the active emulator:

```powershell
& "D:\02_Projects\Hayday-Bot-Pro\.venv\Scripts\python.exe" tools/hayday_zoom_injector.py `
    --apkm "D:\Path\To\HayDay_new_version.apkm" `
    --device "127.0.0.1:21503" `
    --min-zoom 30 `
    --default-zoom 10 `
    --max-zoom 170
```

### Step 2: What the Tool Automatically Performs
1. **Extracts** `assets/data/game_config.csv` from the official game split asset pack.
2. **Patches** `MinZoom: 30`, `DefaultZoom: 10`, and `MaxZoom: 170` (and mobile equivalents).
3. **Calculates** the new SHA-1 cryptographic hash of the modified CSV.
4. **Pushes** the file to `HD/x64/Release/injecthacks/game_config.csv` for `premium.exe`.
5. **Synchronizes** the new SHA-1 hash into `/data/data/com.supercell.hayday/update/fingerprint.json` on the device.
6. **Sets Permissions** (`chmod 777`) on the remote update directory.

---

## 3. Verification Commands

Verify that the patched file and fingerprint are aligned on the emulator:

```powershell
adb -s 127.0.0.1:21503 shell "ls -la /data/data/com.supercell.hayday/update/data/game_config.csv"
adb -s 127.0.0.1:21503 shell "cat /data/data/com.supercell.hayday/update/fingerprint.json | grep -o '\"file\":\"data/game_config.csv\",\"sha\":\"[^\"]*\"'"
```

---

## 4. Manual Fallback Steps

If running without the CLI script:
1. Open the APK with 7-Zip or Python `zipfile`.
2. Extract `assets/data/game_config.csv`.
3. Modify line `MinZoom,50,,` to `MinZoom,30,,`.
4. Calculate SHA-1: `Get-FileHash -Algorithm SHA1 game_config.csv`.
5. Pull `/data/data/com.supercell.hayday/update/fingerprint.json`, replace the `"sha"` value under `"data/game_config.csv"`, and push both files back with `chmod 777`.
