#!/usr/bin/env python3
"""
Install Hay Day APKM Bundle directly to connected Android Emulators (LDPlayer / MEmu)
using Android Split APK multi-package manager session.
"""

import os
import sys
import zipfile
import subprocess
import tempfile
import argparse

def get_adb_devices(adb_cmd="adb"):
    try:
        res = subprocess.run([adb_cmd, "devices"], capture_output=True, text=True, check=True)
        lines = res.stdout.strip().splitlines()[1:]
        devices = []
        for line in lines:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        return devices
    except Exception as e:
        print(f"[-] Failed to run adb devices: {e}")
        return []

def install_apkm(apkm_path, device=None, adb_cmd="adb"):
    if not os.path.isfile(apkm_path):
        print(f"[-] Error: APKM file not found at: {apkm_path}")
        return False

    devices = get_adb_devices(adb_cmd)
    if not devices:
        print("[-] No running Android emulator / device detected via ADB.")
        print("    Please start your LDPlayer or MEmu instance first.")
        return False

    target_device = device if device else devices[0]
    print(f"[+] Target ADB Device: {target_device}")

    # Check device ABI
    abi_res = subprocess.run([adb_cmd, "-s", target_device, "shell", "getprop", "ro.product.cpu.abi"],
                             capture_output=True, text=True)
    device_abi = abi_res.stdout.strip()
    print(f"[+] Device primary ABI: {device_abi}")

    is_64bit = "arm64" in device_abi or "x86_64" in device_abi
    selected_arch = "split_config.arm64_v8a.apk" if is_64bit else "split_config.armeabi_v7a.apk"

    print(f"[+] Reading APKM bundle: {apkm_path}")
    with zipfile.ZipFile(apkm_path, 'r') as z:
        entries = z.namelist()
        
        # Select required splits
        splits_to_extract = ["base.apk", "split_install_time_asset_pack.apk"]
        if selected_arch in entries:
            splits_to_extract.append(selected_arch)
        elif "split_config.arm64_v8a.apk" in entries:
            splits_to_extract.append("split_config.arm64_v8a.apk")

        # Include standard dpi and en language if available
        for name in entries:
            if name.startswith("split_config.") and (name.endswith("dpi.apk") or name in ["split_config.en.apk", "split_config.zh.apk"]):
                if name not in splits_to_extract and "arm" not in name:
                    splits_to_extract.append(name)

        print(f"[+] Splits selected for installation ({len(splits_to_extract)} files):")
        for s in splits_to_extract:
            print(f"    - {s}")

        with tempfile.TemporaryDirectory(prefix="hayday_install_") as tmpdir:
            extracted_files = []
            for split in splits_to_extract:
                if split in entries:
                    print(f"[+] Extracting {split}...")
                    target_file = os.path.join(tmpdir, split)
                    with open(target_file, "wb") as f_out, z.open(split) as f_in:
                        f_out.write(f_in.read())
                    extracted_files.append(target_file)

            print("[+] Installing Split APKs to emulator via 'adb install-multiple'...")
            cmd = [adb_cmd, "-s", target_device, "install-multiple", "-r", "-d"] + extracted_files
            res = subprocess.run(cmd, capture_output=True, text=True)
            
            if res.returncode == 0 and "Success" in res.stdout:
                print("\n" + "="*50)
                print(" [SUCCESS] Hay Day installed successfully with all assets!")
                print("="*50)
                return True
            else:
                print(f"[-] Installation failed: {res.stderr}\n{res.stdout}")
                return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Install Hay Day APKM bundle to Android emulator")
    parser.add_argument("--apkm", default=r"D:\Download\LDplayer\com.supercell.hayday_1.72.84-2201_2arch_6dpi_25lang_1feat_bd1e15235028441de44b5e7b9d5c238f_apkmirror.com.apkm",
                        help="Path to the .apkm file")
    parser.add_argument("--device", default=None, help="ADB Device ID")
    parser.add_argument("--adb", default="adb", help="Path to adb executable")
    args = parser.parse_args()

    install_apkm(args.apkm, device=args.device, adb_cmd=args.adb)
