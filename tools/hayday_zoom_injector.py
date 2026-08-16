#!/usr/bin/env python3
"""
Universal Hay Day Zoom Injector & Fingerprint Synchronizer
Works across any Hay Day version (1.72.x+) by extracting the exact game_config.csv
schema from the game package, applying zoom overrides, recalculating SHA-1 hashes,
and updating both the device update/ directory and the bot's injecthacks/ directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

DEFAULT_RELEASE_INJECT_DIR = Path(r"D:\02_Projects\Hayday-Bot-Pro\HD\x64\Release\injecthacks")
DEFAULT_DEVICE = "127.0.0.1:21503"
PACKAGE_NAME = "com.supercell.hayday"

def extract_game_config_from_package(package_path: Path) -> bytes:
    """Extracts game_config.csv from either an APKM bundle, asset pack APK, or standard APK."""
    print(f"[*] Reading package: {package_path}")
    with zipfile.ZipFile(package_path, "r") as z:
        # Check if it's an APKM bundle containing split APKs
        namelist = z.namelist()
        for name in namelist:
            if "asset_pack" in name and name.endswith(".apk"):
                print(f"[*] Found embedded asset pack: {name}")
                with zipfile.ZipFile(z.open(name), "r") as az:
                    for inner in az.namelist():
                        if inner.endswith("game_config.csv") and not inner.startswith("map"):
                            print(f"[+] Extracted {inner} from {name}")
                            return az.read(inner)

        # Check standard APK or directly contained game_config.csv
        for name in namelist:
            if name.endswith("game_config.csv") and not name.startswith("map"):
                print(f"[+] Extracted {name}")
                return z.read(name)

    raise FileNotFoundError(f"Could not find game_config.csv inside {package_path}")

def patch_zoom_configuration(
    csv_bytes: bytes,
    min_zoom: int = 30,
    default_zoom: int = 10,
    max_zoom: int = 170,
    min_zoom_mobile: int = 20,
    default_zoom_mobile: int = 10,
    max_zoom_mobile: int = 170,
) -> bytes:
    """Patches zoom parameters in the raw CSV string while maintaining exact line endings and structure."""
    lines = csv_bytes.decode("utf-8", errors="ignore").splitlines()
    patched_lines = []

    replacements = {
        "MinZoom": str(min_zoom),
        "DefaultZoom": str(default_zoom),
        "MaxZoom": str(max_zoom),
        "MinZoomMobile": str(min_zoom_mobile),
        "DefaultZoomMobile": str(default_zoom_mobile),
        "MaxZoomMobile": str(max_zoom_mobile),
        "MinZoomSlowMobile": str(min_zoom_mobile),
        "DefaultZoomSlowMobile": str(default_zoom_mobile),
        "MaxZoomSlowMobile": str(max_zoom_mobile),
    }

    for line in lines:
        parts = line.split(",")
        key = parts[0].strip() if parts else ""
        if key in replacements:
            new_val = replacements[key]
            # Replace the second token with our new value
            if len(parts) > 1:
                parts[1] = new_val
                line = ",".join(parts)
            else:
                line = f"{key},{new_val},,"
        patched_lines.append(line)

    return ("\r\n".join(patched_lines) + "\r\n").encode("utf-8")

def sync_to_emulator(device: str, patched_csv: bytes, sha1_hash: str) -> None:
    """Pushes patched game_config.csv and updates fingerprint.json on the emulator."""
    print(f"[*] Connecting to emulator: {device}")
    tmp_dir = tempfile.mkdtemp(prefix="hd_sync_")
    try:
        local_csv = Path(tmp_dir) / "game_config.csv"
        local_fp = Path(tmp_dir) / "fingerprint.json"
        local_csv.write_bytes(patched_csv)

        # Pull fingerprint.json from device
        res = subprocess.run(
            ["adb", "-s", device, "exec-out", f"cat /data/data/{PACKAGE_NAME}/update/fingerprint.json"],
            capture_output=True,
            check=False,
        )

        if res.returncode == 0 and len(res.stdout) > 50:
            fp_data = json.loads(res.stdout.decode("utf-8"))
            updated = False
            for entry in fp_data.get("files", []):
                if entry.get("file") == "data/game_config.csv":
                    old_sha = entry.get("sha")
                    print(f"[*] Updating fingerprint.json entry: {old_sha} -> {sha1_hash}")
                    entry["sha"] = sha1_hash
                    updated = True
                    break

            if updated:
                local_fp.write_text(json.dumps(fp_data, separators=(",", ":")), encoding="utf-8")
                # Push both files
                subprocess.run(["adb", "-s", device, "push", str(local_csv), "/sdcard/temp_game_config.csv"], check=True)
                subprocess.run(["adb", "-s", device, "push", str(local_fp), "/sdcard/temp_fingerprint.json"], check=True)

                remote_cmds = (
                    f"su -c 'mkdir -p /data/data/{PACKAGE_NAME}/update/data && "
                    f"cp /sdcard/temp_game_config.csv /data/data/{PACKAGE_NAME}/update/data/game_config.csv && "
                    f"chmod 777 /data/data/{PACKAGE_NAME}/update/data/game_config.csv && "
                    f"cp /sdcard/temp_fingerprint.json /data/data/{PACKAGE_NAME}/update/fingerprint.json && "
                    f"chmod 777 /data/data/{PACKAGE_NAME}/update/fingerprint.json && "
                    f"rm /sdcard/temp_game_config.csv /sdcard/temp_fingerprint.json'"
                )
                subprocess.run(["adb", "-s", device, "shell", remote_cmds], check=True)
                print(f"[SUCCESS] Injected game_config.csv and synchronized fingerprint.json on {device}!")
            else:
                print("[-] Warning: data/game_config.csv not found in fingerprint.json, pushing raw file.")
                subprocess.run(["adb", "-s", device, "push", str(local_csv), f"/data/data/{PACKAGE_NAME}/update/data/game_config.csv"], check=True)
        else:
            print("[-] Warning: fingerprint.json not found on device, pushing game_config.csv directly.")
            subprocess.run(["adb", "-s", device, "push", str(local_csv), f"/data/data/{PACKAGE_NAME}/update/data/game_config.csv"], check=True)

    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

def main():
    parser = argparse.ArgumentParser(description="Universal Hay Day Zoom Injector & Fingerprint Synchronizer")
    parser.add_argument("--apkm", type=Path, help="Path to Hay Day APK or APKM package")
    parser.add_argument("--device", type=str, default=DEFAULT_DEVICE, help="Target ADB device endpoint")
    parser.add_argument("--min-zoom", type=int, default=30, help="Minimum zoom override (default: 30)")
    parser.add_argument("--default-zoom", type=int, default=10, help="Default zoom override (default: 10)")
    parser.add_argument("--max-zoom", type=int, default=170, help="Maximum zoom override (default: 170)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_RELEASE_INJECT_DIR, help="Local injecthacks destination")
    parser.add_argument("--no-device-sync", action="store_true", help="Skip pushing directly to ADB device")

    args = parser.parse_args()

    # Determine input package
    if args.apkm and args.apkm.exists():
        raw_csv = extract_game_config_from_package(args.apkm)
    else:
        # Fallback to searching common download folders
        candidates = [
            Path(r"D:\Download\LDplayer\com.supercell.hayday_1.72.84-2201_2arch_6dpi_25lang_1feat_bd1e15235028441de44b5e7b9d5c238f_apkmirror.com.apkm"),
            Path(r"D:\Download\com.supercell.hayday_1.72.84-2201_2arch_2dpi_24lang_4bdc49c3c4b2cc459e1687ce27a2d7ad_apkmirror.com.apkm"),
        ]
        found = None
        for c in candidates:
            if c.exists():
                found = c
                break
        if not found:
            raise FileNotFoundError("Please provide --apkm path to Hay Day APK/APKM bundle.")
        raw_csv = extract_game_config_from_package(found)

    print(f"[+] Stock configuration extracted ({len(raw_csv)} bytes)")
    patched = patch_zoom_configuration(
        raw_csv,
        min_zoom=args.min_zoom,
        default_zoom=args.default_zoom,
        max_zoom=args.max_zoom,
    )
    new_sha1 = hashlib.sha1(patched).hexdigest()
    print(f"[+] Patched configuration generated ({len(patched)} bytes, SHA-1: {new_sha1})")

    # Save to local injecthacks directory
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        dest = args.output_dir / "game_config.csv"
        dest.write_bytes(patched)
        print(f"[+] Saved patched file to: {dest}")

    # Synchronize to emulator
    if not args.no_device_sync:
        sync_to_emulator(args.device, patched, new_sha1)

if __name__ == "__main__":
    main()
