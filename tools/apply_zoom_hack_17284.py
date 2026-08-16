#!/usr/bin/env python3
"""
Generate and inject Hay Day 1.72.84 Zoom Hack with synchronized fingerprint.json SHA1 verification.
"""

import zipfile
import hashlib
import json
import subprocess
import os
import shutil
import tempfile
from pathlib import Path

APKM_PATH = r"D:\Download\LDplayer\com.supercell.hayday_1.72.84-2201_2arch_6dpi_25lang_1feat_bd1e15235028441de44b5e7b9d5c238f_apkmirror.com.apkm"
RELEASE_INJECT_DIR = Path(r"D:\02_Projects\Hayday-Bot-Pro\HD\x64\Release\injecthacks")
ADB_DEVICE = "127.0.0.1:21503"

def extract_stock_game_config() -> bytes:
    with zipfile.ZipFile(APKM_PATH, 'r') as z:
        with zipfile.ZipFile(z.open('split_install_time_asset_pack.apk'), 'r') as az:
            return az.read('assets/data/game_config.csv')

def patch_zoom(stock_csv: bytes) -> bytes:
    lines = stock_csv.decode('utf-8', errors='ignore').splitlines()
    patched_lines = []
    for line in lines:
        parts = line.split(',')
        key = parts[0].strip()
        if key == 'MinZoom':
            line = 'MinZoom,30,,'
        elif key == 'DefaultZoom':
            line = 'DefaultZoom,10,,'
        elif key == 'MaxZoom':
            line = 'MaxZoom,170,,'
        elif key == 'MinZoomMobile':
            line = 'MinZoomMobile,20,,'
        elif key == 'DefaultZoomMobile':
            line = 'DefaultZoomMobile,10,,'
        elif key == 'MaxZoomMobile':
            line = 'MaxZoomMobile,170,,'
        elif key == 'MinZoomSlowMobile':
            line = 'MinZoomSlowMobile,20,,'
        elif key == 'DefaultZoomSlowMobile':
            line = 'DefaultZoomSlowMobile,10,,'
        elif key == 'MaxZoomSlowMobile':
            line = 'MaxZoomSlowMobile,170,,'
        patched_lines.append(line)
    return ('\r\n'.join(patched_lines) + '\r\n').encode('utf-8')

def main():
    print("[+] Extracting official 1.72.84 game_config.csv from asset pack...")
    stock_csv = extract_stock_game_config()
    print(f"[+] Stock CSV size: {len(stock_csv)} bytes, Stock SHA1: {hashlib.sha1(stock_csv).hexdigest()}")

    print("[+] Applying optimized zoom parameters (MinZoom: 30, DefaultZoom: 10, MaxZoom: 170)...")
    patched_csv = patch_zoom(stock_csv)
    new_sha1 = hashlib.sha1(patched_csv).hexdigest()
    print(f"[+] Patched CSV size: {len(patched_csv)} bytes, New SHA1: {new_sha1}")

    # 1. Update local injecthacks directory for premium.exe
    RELEASE_INJECT_DIR.mkdir(parents=True, exist_ok=True)
    local_zoom_file = RELEASE_INJECT_DIR / "game_config.csv"
    local_zoom_file.write_bytes(patched_csv)
    print(f"[+] Saved updated 1.72.84 zoom hack to {local_zoom_file}")

    # 2. Pull fingerprint.json from device
    print(f"[+] Pulling fingerprint.json from emulator ({ADB_DEVICE})...")
    tmp_dir = tempfile.mkdtemp(prefix="hd_zoom_")
    try:
        tmp_fp = Path(tmp_dir) / "fingerprint.json"
        cmd = ["adb", "-s", ADB_DEVICE, "exec-out", "cat", "/data/data/com.supercell.hayday/update/fingerprint.json"]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0 and len(res.stdout) > 100:
            fp_data = json.loads(res.stdout.decode('utf-8'))
            updated = False
            for entry in fp_data.get('files', []):
                if entry.get('file') == 'data/game_config.csv':
                    print(f"[+] Updating fingerprint entry from {entry.get('sha')} -> {new_sha1}")
                    entry['sha'] = new_sha1
                    updated = True
                    break
            if updated:
                tmp_fp.write_text(json.dumps(fp_data, separators=(',', ':')), encoding='utf-8')
                
                # Push both to emulator
                print("[+] Pushing updated fingerprint.json and game_config.csv to emulator...")
                subprocess.run(["adb", "-s", ADB_DEVICE, "push", str(local_zoom_file), "/sdcard/temp_game_config.csv"], check=True)
                subprocess.run(["adb", "-s", ADB_DEVICE, "push", str(tmp_fp), "/sdcard/temp_fingerprint.json"], check=True)

                cmds = (
                    "su -c 'mkdir -p /data/data/com.supercell.hayday/update/data && "
                    "cp /sdcard/temp_game_config.csv /data/data/com.supercell.hayday/update/data/game_config.csv && "
                    "chmod 777 /data/data/com.supercell.hayday/update/data/game_config.csv && "
                    "cp /sdcard/temp_fingerprint.json /data/data/com.supercell.hayday/update/fingerprint.json && "
                    "chmod 777 /data/data/com.supercell.hayday/update/fingerprint.json && "
                    "rm /sdcard/temp_game_config.csv /sdcard/temp_fingerprint.json'"
                )
                subprocess.run(["adb", "-s", ADB_DEVICE, "shell", cmds], check=True)
                print("[SUCCESS] 1.72.84 Zoom Hack and Synchronized Fingerprint Injected Successfully!")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

if __name__ == '__main__':
    main()
