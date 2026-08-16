# Hay Day Zoom Injection & Camera Modding Guide

This document explains the technical architecture, validation mechanisms, and automated workflow for injecting custom camera and zoom configurations into Supercell's Hay Day.

---

## 1. Architectural Overview

Hay Day manages camera bounds, view distances, and UI scales via a primary CSV configuration file:
* **Internal Path:** `assets/data/game_config.csv` (inside `split_install_time_asset_pack.apk` or `base.apk`)
* **Runtime Override Path:** `/data/data/com.supercell.hayday/update/data/game_config.csv`
* **Validation Manifest:** `/data/data/com.supercell.hayday/update/fingerprint.json`

### Key Zoom Parameters in `game_config.csv`

| Parameter | Stock Value | Optimized Value | Description |
| :--- | :--- | :--- | :--- |
| `MinZoom` | `50` | `30` | Maximum distance the camera can zoom out (lower = wider view). |
| `DefaultZoom` | `100` | `10` | Initial zoom level upon entering farm / switching accounts. |
| `MaxZoom` | `150` | `170` | Maximum close-up zoom level. |
| `MinZoomMobile` | `25` | `20` | Minimum zoom on mobile layout devices. |
| `DefaultZoomMobile`| `60` | `10` | Default zoom on mobile layout devices. |
| `MaxZoomMobile` | `100` | `170` | Maximum zoom on mobile layout devices. |
| `MinZoomSlowMobile`| `37` | `20` | Minimum zoom for slower animation modes. |

---

## 2. Supercell Fingerprint & Asset Validation

In modern Hay Day versions (1.70+), Supercell enforces cryptographic integrity over the `update/` directory:

1. **Hash Verification:** When Hay Day boots, `libg.so` reads `/data/data/com.supercell.hayday/update/fingerprint.json`.
2. **SHA-1 Matching:** It computes the `SHA-1` hash of all files in `update/data/`.
3. **Rejection Condition:** If the SHA-1 of `/data/data/com.supercell.hayday/update/data/game_config.csv` does **not** match the `sha` field in `fingerprint.json`, the game engine discards the override file and reverts to stock internal assets.
4. **Resolution:** Whenever `game_config.csv` is modified, `fingerprint.json` **must** be updated simultaneously with the exact new SHA-1 hash before launching the game.

---

## 3. Automated Injection Workflow

```mermaid
flowchart TD
    A[New Hay Day APK / APKM] -->|Extract| B[assets/data/game_config.csv]
    B -->|Patch Parameters| C[Patched game_config.csv]
    C -->|Compute SHA-1| D[New Hash]
    D -->|Update Entry| E[fingerprint.json]
    C -->|Push via ADB| F[/data/data/com.supercell.hayday/update/data/game_config.csv]
    E -->|Push via ADB| G[/data/data/com.supercell.hayday/update/fingerprint.json]
    C -->|Sync to Bot| H[HD/x64/Release/injecthacks/game_config.csv]
```

### Command-Line Execution
Run the automated tool against any APKM package or active emulator:
```powershell
python tools/hayday_zoom_injector.py --apkm "D:\Path\To\HayDay.apkm" --device 127.0.0.1:21503
```

---

## 4. Troubleshooting

* **Black Screen on Launch:** Occurs when an outdated `game_config.csv` with an incompatible schema (e.g. 52 KB vs 54 KB) is injected into a newer game engine. Always extract the base CSV from the matching game version.
* **Zoom Reverts to Stock:** Occurs when `fingerprint.json` was not updated with the new SHA-1 hash. Re-run `hayday_zoom_injector.py` with `--sync-fingerprint`.
* **Permission Denied:** Ensure ADB has root access (`adb shell id` shows `uid=0(root)`), or run `chmod 777` on the update directory.
