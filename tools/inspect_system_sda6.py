from tools.inject_cert_direct_vhd import DynamicVhd, le16, le32
from pathlib import Path

vhd = DynamicVhd(Path(r"D:\01_Apps\Installed\Program Files\Microvirt\MEmu\image\120\MEmu120-2026080500037FFF-disk1.vmdk"))
base_sector = 67384
base = base_sector * 512
super_off = base + 1024
super_data = bytearray(vhd.read(super_off, 1024))
block_size = 1024 << le32(super_data, 24)
blocks_count = le32(super_data, 4)
free_blocks = le32(super_data, 12)
free_inodes = le32(super_data, 16)
blocks_per_group = le32(super_data, 32)
inodes_per_group = le32(super_data, 40)
inode_size = le16(super_data, 88)
groups = (blocks_count + blocks_per_group - 1) // blocks_per_group
print(f"sda6: block_size={block_size}, groups={groups}, free_blocks={free_blocks}, free_inodes={free_inodes}")

# Read root inode 2
bg0 = vhd.read(base + block_size, 32)
itable_blk = le32(bg0, 8)
root_ino_data = vhd.read(base + itable_blk * block_size + (2-1)*inode_size, inode_size)
print(f"Root inode mode: {oct(le16(root_ino_data, 0))}, flags: {hex(le32(root_ino_data, 32))}")

# Read root dir blocks
# Check if extent based
magic = le16(root_ino_data, 40)
print(f"Extent magic: {hex(magic)}")
if magic == 0xF30A:
    entries = le16(root_ino_data, 42)
    depth = le16(root_ino_data, 46)
    print(f"Extent entries: {entries}, depth: {depth}")
    # read leaf
    leaf_blk = le32(root_ino_data, 52 + 4) | (le16(root_ino_data, 52 + 2) << 32)
    leaf_len = le16(root_ino_data, 52 + 0)
    print(f"Leaf physical block: {leaf_blk}, len: {leaf_len}")
    dir_data = vhd.read(base + leaf_blk * block_size, block_size)
    off = 0
    while off < len(dir_data):
        ino = le32(dir_data, off)
        rec_len = le16(dir_data, off + 4)
        name_len = dir_data[off + 6]
        ftype = dir_data[off + 7]
        if rec_len == 0 or ino == 0: break
        name = dir_data[off + 8 : off + 8 + name_len].decode('latin1', errors='replace')
        print(f"  Entry: {name} (ino={ino}, ftype={ftype})")
        off += rec_len
