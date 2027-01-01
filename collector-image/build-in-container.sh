#!/bin/sh
set -eu
# Internal entry point, invoked by build.sh in an amd64 Alpine container.
# Keep host-specific tools out of the build. Package versions are recorded in
# the image so a maintainer can inspect the environment used for each build.
apk add --no-cache python3 pciutils usbutils kmod squashfs-tools cpio grub-efi mtools >/dev/null
mkdir -p /build/root /build/asset /build/modules /build/efi
# Only these three components are taken from the original asset. The original
# MSHELL overlay, startup services and EFI configuration are never installed.
tar -xzf /input/asset.tar.gz -C /build/asset ./vmlinuz-lts ./modloop-lts
unsquashfs -f -d /build/modules /build/asset/modloop-lts 'modules/6.18.35-0-lts' >/dev/null
# Build a fresh userspace. This keeps the collector independent of MSHELL's
# services and avoids modifying the MSHELL release or its boot configuration.
apk --root /build/root --initdb --keys-dir /etc/apk/keys --repositories-file /etc/apk/repositories add --no-cache alpine-baselayout busybox python3 pciutils usbutils kmod iasl gcompat ca-certificates wpa_supplicant iw iproute2 >/dev/null
mkdir -p /build/root/lib/modules/6.18.35-0-lts /build/root/opt/hardware-sniffer /build/root/proc /build/root/sys /build/root/dev /build/root/run /build/root/mnt/boot
mkdir -p /build/root/opt/collector /build/root/opt/opcore
cp /input/build/network.sh /input/build/udhcpc.sh /input/build/multiboot.py /input/build/recovery.py /input/build/progress.py /build/root/opt/collector/
cp -R /input/build/macrecovery /build/root/opt/collector/
# Copy only the runtime files needed by the collector. The checked-out
# working trees determine the build; .git and Python caches are excluded.
(cd /input/opcore && tar --exclude=__pycache__ --exclude='*.pyc' -cf - OpCore-Simplify.py updater.py Scripts LICENSE) | (cd /build/root/opt/opcore && tar -xf -)
cp /input/build/init /build/root/init
chmod 755 /build/root/init
(cd /input/sniffer && tar --exclude=.git --exclude=__pycache__ --exclude='*.pyc' -cf - Hardware-Sniffer-CLI.py HardwareSniffer.py Scripts LICENSE) | (cd /build/root/opt/hardware-sniffer && tar -xf -)
# The initramfs needs storage and input drivers before the full modloop can
# be mounted. Resolve their dependencies against the MSHELL kernel version.
# Resolve the early storage, filesystem and bus modules against this exact kernel.
cp /build/modules/modules/6.18.35-0-lts/modules.* /build/root/lib/modules/6.18.35-0-lts/
for name in loop squashfs vfat nls_utf8 nls_cp437 nls_iso8859-1 xhci_pci xhci_hcd ehci_pci ehci_hcd usb_storage uas sd_mod ahci nvme virtio_pci virtio_blk usbhid hid_generic hid_apple hid_logitech_dj hid_logitech_hidpp atkbd i8042 evdev i2c_hid_acpi; do
  modprobe -d /build -S 6.18.35-0-lts --show-depends "$name" 2>/dev/null || true
done > /build/dependencies
# modprobe -d expects /build/lib/modules; create the corresponding source.
if [ ! -s /build/dependencies ]; then
  mkdir -p /build/lib
  ln -s /build/modules/modules /build/lib/modules
  for name in loop squashfs vfat nls_utf8 nls_cp437 nls_iso8859-1 xhci_pci xhci_hcd ehci_pci ehci_hcd usb_storage uas sd_mod ahci nvme virtio_pci virtio_blk usbhid hid_generic hid_apple hid_logitech_dj hid_logitech_hidpp atkbd i8042 evdev i2c_hid_acpi; do
    modprobe -d /build -S 6.18.35-0-lts --show-depends "$name" 2>/dev/null || true
  done > /build/dependencies
fi
[ -s /build/dependencies ] || { echo 'Cannot resolve early modules' >&2; exit 1; }
awk '/^insmod / {print $2}' /build/dependencies | sort -u | while read -r src; do
  rel=${src#/build/lib/modules/6.18.35-0-lts/}
  mkdir -p "/build/root/lib/modules/6.18.35-0-lts/$(dirname "$rel")"
  cp "$src" "/build/root/lib/modules/6.18.35-0-lts/$rel"
done
# Package the fresh root as an initramfs and retain a package manifest plus
# file hashes for diagnosis. GRUB loads this initramfs with the MSHELL kernel.
(cd /build/root && find . -print | cpio -o -H newc 2>/dev/null | gzip -1 > /build/asset/initramfs-collector.gz)
apk --root /build/root info -v | sort > /build/asset/package-manifest.txt
printf 'MSHELL asset SHA-256: d1c1518d8aeef5359c854136ffd0db0eecd382796dd21f6efedd79b0b0f8f79f\nKernel: 6.18.35-0-lts\n' > /build/asset/build-info.txt
{
  (cd /build/root/opt/hardware-sniffer && find . -type f -exec sha256sum {} + | sort)
  printf '\nOpCore-Simplify files:\n'
  (cd /build/root/opt/opcore && find . -type f -exec sha256sum {} + | sort)
} >> /build/asset/build-info.txt
grub-mkstandalone -O x86_64-efi --modules='part_msdos fat search search_label linux normal chain test' -o /build/efi/BOOTX64.EFI "boot/grub/grub.cfg=/input/build/grub.cfg"
# One 2048 MiB FAT32 partition for the collector, OpenCore and recovery.
truncate -s 2148532224 /output/"$OUTPUT_NAME"
python3 - /output/"$OUTPUT_NAME" <<'PY'
import struct, sys
with open(sys.argv[1], 'r+b') as f:
    sector=bytearray(512)
    sector[446:462]=struct.pack('<B3sB3sII', 0x80, b'\0\2\0', 0xef, b'\xff\xff\xff', 2048, (2048*1024*1024)//512)
    sector[510:512]=b'\x55\xaa'
    f.write(sector)
PY
image="/output/$OUTPUT_NAME@@1048576"
mformat -i "$image" -F -H 2048 -v OPCOREBOOT ::
mmd -i "$image" ::/EFI ::/EFI/BOOT ::/Reports
mcopy -i "$image" /build/efi/BOOTX64.EFI ::/EFI/BOOT/BOOTX64.EFI
mcopy -i "$image" /build/asset/vmlinuz-lts /build/asset/modloop-lts /build/asset/initramfs-collector.gz ::/
mcopy -i "$image" /build/asset/package-manifest.txt /build/asset/build-info.txt ::/
printf 'Built %s\n' "$OUTPUT_NAME"
