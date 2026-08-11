#!/usr/bin/env python3
"""
Converter script for HaydayMod: NXRTH / YaJing -> Ahjie format.

Supports:
- Legacy NXRTH XOR-hex encrypted files ("NXRTH_NATURE_KEY" / "NXRTH_LOCAL_ACCOUNT_KEY")
- Legacy YaJing AES-256-GCM encrypted files ("HaydayMod.YaJing.asset-payloads.v1.NXRTH_NATURE_KEY.replacement")
- Converts target file(s) into Ahjie AES-256-GCM format ("HaydayMod.Ahjie.asset-payloads.v1.NXRTH_NATURE_KEY.replacement")

Usage:
  python tools/convert_nxrth_yajing_to_ahjie.py HD/x64/Release/injecthacks/inject2.nxrth
  python tools/convert_nxrth_yajing_to_ahjie.py --purpose account --recursive "%APPDATA%/NXRTH_Premium/Backups"
"""

import argparse
import glob
import hashlib
import os
import sys

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    print("Error: 'cryptography' package is required. Install it using: pip install cryptography")
    sys.exit(1)

# Magic Headers
YJ_HDR = b'YaJing\x01'
AHJIE_HDR_ASSET = b'Ahjie\x01\x02'
AHJIE_HDR_ACCOUNT = b'Ahjie\x01\x01'

# Keys
YJ_ASSET_SEED = 'HaydayMod.YaJing.asset-payloads.v1.NXRTH_NATURE_KEY.replacement'
YJ_ASSET_KEY = hashlib.sha256(YJ_ASSET_SEED.encode()).digest()

AHJIE_ASSET_SEED = 'HaydayMod.Ahjie.asset-payloads.v1.NXRTH_NATURE_KEY.replacement'
AHJIE_ASSET_KEY = hashlib.sha256(AHJIE_ASSET_SEED.encode()).digest()

def decrypt_nxrth_xor(hex_bytes, key):
    try:
        hex_str = hex_bytes.decode('ascii', errors='ignore').strip()
        if len(hex_str) <= 32:
            return None
        clean = hex_str[16:-16]
        if len(clean) % 2 != 0:
            return None
        raw = bytes(int(clean[i:i+2], 16) ^ ord(key[(i // 2) % len(key)]) for i in range(0, len(clean), 2))
        return raw
    except Exception:
        return None

def decrypt_payload(data, purpose):
    # Check if already Ahjie format
    if data.startswith(AHJIE_HDR_ASSET) or data.startswith(AHJIE_HDR_ACCOUNT):
        return data, 'Ahjie (Already Converted)'

    # Check if YaJing format
    if data.startswith(YJ_HDR):
        hdr = data[:8]
        nonce = data[8:20]
        tag = data[20:36]
        ct = data[36:]
        try:
            aes = AESGCM(YJ_ASSET_KEY)
            raw = aes.decrypt(nonce, ct + tag, hdr)
            return raw, 'YaJing AES-GCM'
        except Exception as e:
            pass

    # Check if NXRTH XOR format
    xor_key = 'NXRTH_NATURE_KEY' if purpose == 'asset' else 'NXRTH_LOCAL_ACCOUNT_KEY'
    raw = decrypt_nxrth_xor(data, xor_key)
    if raw is not None:
        return raw, 'NXRTH XOR'

    return None, 'Unknown/Unsupported'

def convert_file(filepath, purpose='asset', overwrite=True):
    if not os.path.exists(filepath):
        print(f"[SKIP] File not found: {filepath}")
        return False

    with open(filepath, 'rb') as f:
        data = f.read()

    raw, src_fmt = decrypt_payload(data, purpose)
    if raw is None:
        print(f"[FAIL] Could not decrypt {filepath} (Unknown format)")
        return False

    if src_fmt.startswith('Ahjie'):
        print(f"[OK] {filepath} is already in Ahjie format.")
        return True

    # Encrypt to Ahjie format
    hdr = AHJIE_HDR_ASSET if purpose == 'asset' else AHJIE_HDR_ACCOUNT
    key = AHJIE_ASSET_KEY if purpose == 'asset' else YJ_ASSET_KEY  # Default asset key
    aes = AESGCM(key)

    nonce = os.urandom(12)
    ct_tag = aes.encrypt(nonce, raw, hdr)
    ct = ct_tag[:-16]
    tag = ct_tag[-16:]

    ahjie_payload = hdr + nonce + tag + ct

    # Verify decryption round-trip
    verify_raw = aes.decrypt(nonce, ct + tag, hdr)
    assert verify_raw == raw, "Verification failed during round-trip test!"

    # Write converted file
    out_path = filepath if overwrite else filepath + ".Ahjie"
    with open(out_path, 'wb') as f:
        f.write(ahjie_payload)

    print(f"[SUCCESS] Converted {os.path.basename(filepath)} ({src_fmt} -> Ahjie, {len(raw)} raw bytes)")
    return True

def main():
    parser = argparse.ArgumentParser(description="Convert NXRTH / YaJing files to Ahjie format.")
    parser.add_argument("paths", nargs="+", help="Files or directories to convert")
    parser.add_argument("--purpose", choices=["asset", "account"], default="asset", help="Purpose of payload")
    parser.add_argument("--recursive", action="store_true", help="Recursively process directories")
    args = parser.parse_args()

    files_to_process = []
    for p in args.paths:
        if os.path.isdir(p):
            pattern = os.path.join(p, "**", "*.*") if args.recursive else os.path.join(p, "*.*")
            for entry in glob.glob(pattern, recursive=args.recursive):
                if os.path.isfile(entry) and (entry.endswith('.nxrth') or entry.endswith('.Ahjie') or entry.endswith('.YaJing')):
                    files_to_process.append(entry)
        else:
            files_to_process.append(p)

    print(f"Processing {len(files_to_process)} file(s)...")
    successes = 0
    for f in files_to_process:
        if convert_file(f, purpose=args.purpose):
            successes += 1

    print(f"\nDone. Successfully converted {successes}/{len(files_to_process)} file(s).")

if __name__ == "__main__":
    main()
