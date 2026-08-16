#!/usr/bin/env python3
"""
Direct VHD patcher for MEmu Android 12 Magisk boot ramdisk.
Patches Inode 19 (ramdisk) in sda3 ext2 partition in-place.
"""

import os
import sys
import shutil
import struct
from pathlib import Path
from tools.inject_cert_direct_vhd import DynamicVhd, le16, le32, put_le32

def patch_magisk_ramdisk(vhd_path: Path, new_ramdisk_path: Path, make_backup: bool = True):
    if not vhd_path.is_file():
        raise FileNotFoundError(f"VHD not found at {vhd_path}")
    if not new_ramdisk_path.is_file():
        raise FileNotFoundError(f"New ramdisk not found at {new_ramdisk_path}")

    new_ramdisk_data = new_ramdisk_path.read_bytes()
    new_len = len(new_ramdisk_data)
    print(f"[+] Loaded new Magisk ramdisk: {new_len} bytes")

    if make_backup:
        bak_path = vhd_path.with_suffix('.vmdk.bak_stock_boot')
        if not bak_path.exists():
            print(f"[+] Creating backup of base image: {bak_path}")
            shutil.copy2(vhd_path, bak_path)
            print("[+] Backup created successfully.")
        else:
            print(f"[+] Backup already exists: {bak_path}")

    vhd = DynamicVhd(vhd_path, writable=True)
    try:
        sda3_off = 34304 * 512
        block_size = 1024
        inode_size = 128
        inodes_per_group = 16

        group = (19 - 1) // inodes_per_group
        index = (19 - 1) % inodes_per_group

        bg_off = sda3_off + 2048 + group * 32
        bg = vhd.read(bg_off, 32)
        inode_table_block = le32(bg, 8)

        inode_off = sda3_off + inode_table_block * block_size + index * inode_size
        inode_data = bytearray(vhd.read(inode_off, inode_size))
        old_file_size = le32(inode_data, 4)
        print(f"[+] Current Inode 19 file_size: {old_file_size} bytes")

        # Read block pointers
        blocks = []
        for i in range(12):
            b = le32(inode_data, 40 + i*4)
            if b: blocks.append(b)

        singly = le32(inode_data, 40 + 12*4)
        if singly:
            s_data = vhd.read(sda3_off + singly * block_size, block_size)
            for i in range(0, len(s_data), 4):
                b = le32(s_data, i)
                if b: blocks.append(b)

        doubly = le32(inode_data, 40 + 13*4)
        if doubly:
            d_data = vhd.read(sda3_off + doubly * block_size, block_size)
            for i in range(0, len(d_data), 4):
                s_b = le32(d_data, i)
                if s_b:
                    s_data = vhd.read(sda3_off + s_b * block_size, block_size)
                    for j in range(0, len(s_data), 4):
                        b = le32(s_data, j)
                        if b: blocks.append(b)

        total_cap = len(blocks) * block_size
        print(f"[+] Total allocated blocks for Inode 19: {len(blocks)} ({total_cap} bytes)")
        if new_len > total_cap:
            raise ValueError(f"New ramdisk size ({new_len} bytes) exceeds allocated blocks ({total_cap} bytes)")

        # Pad new_ramdisk_data to fill the used blocks with trailing zeros
        padded_data = new_ramdisk_data + b'\x00' * (total_cap - new_len)

        print("[+] Writing new Magisk ramdisk into allocated blocks...")
        for i, b in enumerate(blocks):
            chunk = padded_data[i * block_size : (i + 1) * block_size]
            vhd.write(sda3_off + b * block_size, chunk)

        # Update Inode 19 file_size
        put_le32(inode_data, 4, new_len)
        vhd.write(inode_off, inode_data)
        print(f"[+] Updated Inode 19 file_size to {new_len} bytes.")

        # Read back to verify
        read_back_inode = vhd.read(inode_off, inode_size)
        verified_size = le32(read_back_inode, 4)
        print(f"[+] Verified Inode 19 file_size on disk: {verified_size} bytes")

        read_first_block = vhd.read(sda3_off + blocks[0] * block_size, 16)
        print(f"[+] Verified magic header of block 0: {read_first_block[:4].hex()} (1f8b0800 = gzip)")

        print("[SUCCESS] Magisk ramdisk patched successfully into base image!")
        return True
    finally:
        vhd.close()

if __name__ == '__main__':
    vhd = Path(r"D:\01_Apps\Installed\Program Files\Microvirt\MEmu\image\120\MEmu120-2026080500037FFF-disk1.vmdk")
    ramdisk = Path(r"network_study/android/magisk_memu_boot/test.cpio.gz")
    patch_magisk_ramdisk(vhd, ramdisk, make_backup=True)
