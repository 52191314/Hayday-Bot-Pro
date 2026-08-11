set -e
rm -rf /data/local/tmp/sda3mnt
mkdir -p /data/local/tmp/sda3mnt
mount -o ro /dev/block/sda3 /data/local/tmp/sda3mnt
cp /data/local/tmp/sda3mnt/kernel-hv /data/local/tmp/kernel-hv
cp /data/local/tmp/sda3mnt/kernel /data/local/tmp/kernel
cp /data/local/tmp/sda3mnt/ramdisk /data/local/tmp/ramdisk
cp /data/local/tmp/sda3mnt/cmdline /data/local/tmp/cmdline
umount /data/local/tmp/sda3mnt
ls -l /data/local/tmp/kernel-hv /data/local/tmp/kernel /data/local/tmp/ramdisk /data/local/tmp/cmdline