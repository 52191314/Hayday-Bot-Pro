from tools.inject_cert_direct_vhd import DynamicVhd, Ext4Image, le16, le32
from pathlib import Path

vhd = DynamicVhd(Path(r"D:\01_Apps\Installed\Program Files\Microvirt\MEmu\image\120\MEmu120-2026080500037FFF-disk1.vmdk"))
ext = Ext4Image(vhd)
ext.base = 67384 * 512
ext.super_off = ext.base + 1024
ext.super = bytearray(ext.disk.read(ext.super_off, 1024))
ext.block_size = 1024 << le32(ext.super, 24)
ext.blocks_count = le32(ext.super, 4)
ext.free_blocks = le32(ext.super, 12)
ext.free_inodes = le32(ext.super, 16)
ext.blocks_per_group = le32(ext.super, 32)
ext.inodes_per_group = le32(ext.super, 40)
ext.inode_size = le16(ext.super, 88)
ext.groups = (ext.blocks_count + ext.blocks_per_group - 1) // ext.blocks_per_group
ext.gdt_off = ext.base + ext.block_size
ext.gdt = bytearray(ext.disk.read(ext.gdt_off, ext.groups * 32))

print("Looking up /system/etc or /etc on sda6...")
for path in ["/", "/etc", "/system", "/system/etc"]:
    try:
        ino = ext.lookup(path)
        print(f"  Found {path} -> inode {ino}")
        entries = ext.directory_entries(ino)
        print(f"    Total entries in {path}: {len(entries)}")
        for e in entries[:10]:
            print(f"      {e['name']} ({e['file_type']}, ino={e['inode']})")
    except Exception as ex:
        print(f"  Lookup {path} failed: {ex}")
