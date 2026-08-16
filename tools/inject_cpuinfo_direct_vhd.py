#!/usr/bin/env python3
"""
Direct VHD injector for cpuinfo.arm64.txt and cpuinfo.arm.txt on MEmu Android 12 base image.
Injects missing Houdini Native Bridge files directly into /system/etc ext4 partition on sda6.
"""

from __future__ import annotations

import argparse
import math
import shutil
import struct
import time
from pathlib import Path

SECTOR = 512
PARTITION_START_SECTOR = 67384  # sda6 on Android 12 disk1.vmdk
PARTITION_OFFSET = PARTITION_START_SECTOR * SECTOR

EXT4_SUPER_MAGIC = 0xEF53
EXT4_EXTENTS_FL = 0x00080000
EXT4_INDEX_FL = 0x00001000
EXT4_NOCOMPR_FL = 0x00000080
EXTENT_HEADER_MAGIC = 0xF30A

CPUINFO_ARM64_CONTENT = b"""processor\t: 0
BogoMIPS\t: 38.40
Features\t: fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp
CPU implementer\t: 0x41
CPU architecture: 8
CPU variant\t: 0x0
CPU part\t: 0xd03
CPU revision\t: 4

processor\t: 1
BogoMIPS\t: 38.40
Features\t: fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp
CPU implementer\t: 0x41
CPU architecture: 8
CPU variant\t: 0x0
CPU part\t: 0xd03
CPU revision\t: 4

processor\t: 2
BogoMIPS\t: 38.40
Features\t: fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp
CPU implementer\t: 0x41
CPU architecture: 8
CPU variant\t: 0x0
CPU part\t: 0xd03
CPU revision\t: 4

processor\t: 3
BogoMIPS\t: 38.40
Features\t: fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp
CPU implementer\t: 0x41
CPU architecture: 8
CPU variant\t: 0x0
CPU part\t: 0xd03
CPU revision\t: 4

Hardware\t: Qualcomm Technologies, Inc SM8450
"""

def le16(buf: bytes | bytearray, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]

def le32(buf: bytes | bytearray, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]

def put_le16(buf: bytearray, off: int, val: int) -> None:
    struct.pack_into("<H", buf, off, val)

def put_le32(buf: bytearray, off: int, val: int) -> None:
    struct.pack_into("<I", buf, off, val)

def min_dir_rec_len(name_len: int) -> int:
    return ((8 + name_len + 3) // 4) * 4

from tools.inject_cert_direct_vhd import DynamicVhd

class Ext4Image12:
    def __init__(self, disk: DynamicVhd) -> None:
        self.disk = disk
        self.base = PARTITION_OFFSET
        self.super_off = self.base + 1024
        self.super = bytearray(self.disk.read(self.super_off, 1024))
        if le16(self.super, 56) != EXT4_SUPER_MAGIC:
            raise RuntimeError(f"partition at offset {self.base} does not look like ext4")

        self.block_size = 1024 << le32(self.super, 24)
        self.blocks_count = le32(self.super, 4)
        self.free_blocks = le32(self.super, 12)
        self.free_inodes = le32(self.super, 16)
        self.blocks_per_group = le32(self.super, 32)
        self.inodes_per_group = le32(self.super, 40)
        self.inode_size = le16(self.super, 88)
        self.groups = math.ceil(self.blocks_count / self.blocks_per_group)
        self.gdt_off = self.base + self.block_size
        self.gdt = bytearray(self.disk.read(self.gdt_off, self.groups * 32))

    def block_off(self, block_no: int) -> int:
        return self.base + block_no * self.block_size

    def read_block(self, block_no: int) -> bytes:
        return self.disk.read(self.block_off(block_no), self.block_size)

    def write_block(self, block_no: int, data: bytes) -> None:
        if len(data) != self.block_size:
            raise ValueError("wrong block size")
        self.disk.write(self.block_off(block_no), data)

    def group_desc(self, group: int) -> dict[str, int]:
        off = group * 32
        return {
            "block_bitmap": le32(self.gdt, off),
            "inode_bitmap": le32(self.gdt, off + 4),
            "inode_table": le32(self.gdt, off + 8),
            "free_blocks": le16(self.gdt, off + 12),
            "free_inodes": le16(self.gdt, off + 14),
            "used_dirs": le16(self.gdt, off + 16),
            "flags": le16(self.gdt, off + 18),
        }

    def put_group_count(self, group: int, free_blocks: int | None = None, free_inodes: int | None = None) -> None:
        off = group * 32
        if free_blocks is not None:
            put_le16(self.gdt, off + 12, free_blocks)
        if free_inodes is not None:
            put_le16(self.gdt, off + 14, free_inodes)

    def inode_offset(self, inode_no: int) -> int:
        group = (inode_no - 1) // self.inodes_per_group
        index = (inode_no - 1) % self.inodes_per_group
        gd = self.group_desc(group)
        return self.base + gd["inode_table"] * self.block_size + index * self.inode_size

    def read_inode(self, inode_no: int) -> bytearray:
        return bytearray(self.disk.read(self.inode_offset(inode_no), self.inode_size))

    def write_inode(self, inode_no: int, data: bytes | bytearray) -> None:
        self.disk.write(self.inode_offset(inode_no), data)

    def extents(self, inode: bytes | bytearray) -> list[tuple[int, int, int]]:
        data = inode[40 : 40 + 60]
        if le16(data, 0) != EXTENT_HEADER_MAGIC:
            raise NotImplementedError("direct blocks only implemented for extent inodes")
        entries = le16(data, 2)
        depth = le16(data, 6)
        if depth != 0:
            raise NotImplementedError("multi-depth extents not implemented")
        out = []
        for i in range(entries):
            off = 12 + i * 12
            logical = le32(data, off)
            length = le16(data, off + 4)
            start_hi = le16(data, off + 6)
            start_lo = le32(data, off + 8)
            out.append((logical, length, (start_hi << 32) | start_lo))
        return out

    def file_blocks(self, inode: bytes | bytearray) -> tuple[int, list[int]]:
        size = le32(inode, 4) | (le32(inode, 108) << 32)
        blocks: list[int] = []
        for _logical, length, start in self.extents(inode):
            blocks.extend(start + i for i in range(length))
        return size, blocks

    def directory_entries(self, inode_no: int) -> list[dict[str, int | str]]:
        inode = self.read_inode(inode_no)
        _size, blocks = self.file_blocks(inode)
        entries: list[dict[str, int | str]] = []
        for block in blocks:
            data = self.read_block(block)
            pos = 0
            while pos < self.block_size:
                inode_ref = le32(data, pos)
                rec_len = le16(data, pos + 4)
                name_len = data[pos + 6]
                file_type = data[pos + 7]
                if rec_len < 8:
                    break
                name = data[pos + 8 : pos + 8 + name_len].decode("utf-8", "replace")
                if inode_ref:
                    entries.append({
                        "name": name,
                        "inode": inode_ref,
                        "file_type": file_type,
                        "block": block,
                        "pos": pos,
                        "rec_len": rec_len,
                        "name_len": name_len,
                    })
                pos += rec_len
        return entries

    def lookup(self, path: str) -> int:
        inode_no = 2
        for part in [p for p in path.split("/") if p]:
            found = None
            for entry in self.directory_entries(inode_no):
                if entry["name"] == part:
                    found = int(entry["inode"])
                    break
            if found is None:
                raise FileNotFoundError(path)
            inode_no = found
        return inode_no

    def find_free_inode(self, preferred_group: int = 0) -> int:
        for group in list(range(preferred_group, self.groups)) + list(range(0, preferred_group)):
            gd = self.group_desc(group)
            if gd["free_inodes"] == 0:
                continue
            bitmap = self.read_block(gd["inode_bitmap"])
            for idx in range(self.inodes_per_group):
                byte = bitmap[idx // 8]
                if not (byte & (1 << (idx % 8))):
                    return group * self.inodes_per_group + idx + 1
        raise RuntimeError("no free inode found")

    def find_free_block(self, preferred_group: int) -> int:
        groups = list(range(preferred_group, self.groups)) + list(range(0, preferred_group))
        for group in groups:
            gd = self.group_desc(group)
            if gd["free_blocks"] == 0:
                continue
            bitmap = self.read_block(gd["block_bitmap"])
            group_start = group * self.blocks_per_group
            group_limit = min(self.blocks_per_group, self.blocks_count - group_start)
            for idx in range(group_limit):
                if bitmap[idx // 8] & (1 << (idx % 8)):
                    continue
                block = group_start + idx
                raw_off = self.block_off(block)
                if self.disk.is_allocated_range(raw_off, self.block_size):
                    return block
        raise RuntimeError("no free block found in allocated VHD ranges")

    def set_inode_bitmap(self, inode_no: int) -> None:
        group = (inode_no - 1) // self.inodes_per_group
        idx = (inode_no - 1) % self.inodes_per_group
        gd = self.group_desc(group)
        bitmap = bytearray(self.read_block(gd["inode_bitmap"]))
        if bitmap[idx // 8] & (1 << (idx % 8)):
            raise RuntimeError(f"inode {inode_no} is already allocated")
        bitmap[idx // 8] |= 1 << (idx % 8)
        self.write_block(gd["inode_bitmap"], bitmap)
        self.put_group_count(group, free_inodes=gd["free_inodes"] - 1)
        put_le32(self.super, 16, le32(self.super, 16) - 1)

    def set_block_bitmap(self, block: int) -> None:
        group = block // self.blocks_per_group
        idx = block % self.blocks_per_group
        gd = self.group_desc(group)
        bitmap = bytearray(self.read_block(gd["block_bitmap"]))
        if bitmap[idx // 8] & (1 << (idx % 8)):
            raise RuntimeError(f"block {block} is already allocated")
        bitmap[idx // 8] |= 1 << (idx % 8)
        self.write_block(gd["block_bitmap"], bitmap)
        self.put_group_count(group, free_blocks=gd["free_blocks"] - 1)
        put_le32(self.super, 12, le32(self.super, 12) - 1)

    def write_super_and_gdt(self) -> None:
        put_le32(self.super, 48, int(time.time()))
        self.disk.write(self.super_off, self.super)
        self.disk.write(self.gdt_off, self.gdt)

    def add_dir_entry(self, dir_inode_no: int, new_inode_no: int, name: str) -> None:
        entries = self.directory_entries(dir_inode_no)
        if any(e["name"] == name for e in entries):
            print(f"[*] {name} already exists in directory")
            return

        required = min_dir_rec_len(len(name))
        for entry in entries:
            current_min = min_dir_rec_len(int(entry["name_len"]))
            slack = int(entry["rec_len"]) - current_min
            if slack < required:
                continue

            block_no = int(entry["block"])
            pos = int(entry["pos"])
            block = bytearray(self.read_block(block_no))
            put_le16(block, pos + 4, current_min)

            new_pos = pos + current_min
            new_rec_len = int(entry["rec_len"]) - current_min
            put_le32(block, new_pos, new_inode_no)
            put_le16(block, new_pos + 4, new_rec_len)
            block[new_pos + 6] = len(name)
            block[new_pos + 7] = 1  # EXT4_FT_REG_FILE
            block[new_pos + 8 : new_pos + 8 + len(name)] = name.encode("ascii")
            self.write_block(block_no, block)
            print(f"[+] Added dir entry: {name} -> inode {new_inode_no}")
            return

        raise RuntimeError(f"no directory slack available for entry {name}")

    def build_regular_inode(self, data_len: int, block: int) -> bytearray:
        inode = bytearray(self.inode_size)
        now = int(time.time())
        put_le16(inode, 0, 0o100644)
        put_le32(inode, 4, data_len)
        put_le32(inode, 8, now)
        put_le32(inode, 12, now)
        put_le32(inode, 16, now)
        put_le16(inode, 26, 1)
        put_le32(inode, 28, self.block_size // SECTOR)
        put_le32(inode, 32, EXT4_EXTENTS_FL | EXT4_NOCOMPR_FL)
        put_le16(inode, 40, EXTENT_HEADER_MAGIC)
        put_le16(inode, 42, 1)  # entries
        put_le16(inode, 44, 4)  # max extents in inode body
        put_le16(inode, 46, 0)  # depth
        put_le32(inode, 52, 0)  # ee_block
        put_le16(inode, 56, 1)  # ee_len
        put_le16(inode, 58, (block >> 32) & 0xFFFF)
        put_le32(inode, 60, block & 0xFFFFFFFF)
        put_le16(inode, 128, 28)  # i_extra_isize
        return inode

    def inject_file(self, parent_dir_path: str, filename: str, content: bytes) -> None:
        parent_inode = self.lookup(parent_dir_path)
        existing = [e for e in self.directory_entries(parent_inode) if e["name"] == filename]
        if existing:
            print(f"[*] File {filename} already exists at inode {existing[0]['inode']}")
            return

        parent_blocks = self.file_blocks(self.read_inode(parent_inode))[1]
        preferred_block_group = parent_blocks[0] // self.blocks_per_group
        new_inode = self.find_free_inode(0)
        new_block = self.find_free_block(preferred_block_group)

        self.set_inode_bitmap(new_inode)
        self.set_block_bitmap(new_block)

        payload = content + b"\0" * (self.block_size - len(content))
        self.write_block(new_block, payload)
        self.write_inode(new_inode, self.build_regular_inode(len(content), new_block))
        self.add_dir_entry(parent_inode, new_inode, filename)
        self.write_super_and_gdt()
        print(f"[SUCCESS] Injected {filename} ({len(content)} bytes) into {parent_dir_path}")

def inject_all_cpuinfo(vhd_path: Path):
    vhd = DynamicVhd(vhd_path, writable=True)
    try:
        ext = Ext4Image12(vhd)
        print(f"[+] Connected to Android 12 ext4 filesystem on sda6")
        ext.inject_file("system/etc", "cpuinfo.arm64.txt", CPUINFO_ARM64_CONTENT)
        ext.inject_file("system/etc", "cpuinfo.arm.txt", CPUINFO_ARM64_CONTENT)
    finally:
        vhd.close()

if __name__ == '__main__':
    vhd_path = Path(r"D:\01_Apps\Installed\Program Files\Microvirt\MEmu\image\120\MEmu120-2026080500037FFF-disk1.vmdk")
    inject_all_cpuinfo(vhd_path)
