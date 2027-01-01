#!/usr/bin/env python3
"""Check the collector image layout without mounting or modifying it."""

import argparse
import os
import struct


def verify(path):
    with open(path, "rb") as image:
        mbr = image.read(512)
        if len(mbr) != 512 or mbr[510:512] != b"\x55\xaa":
            raise ValueError("Missing MBR signature")

        # The builder creates one active EFI-type partition at the 1 MiB mark.
        entry = mbr[446:462]
        status, partition_type = entry[0], entry[4]
        start, sectors = struct.unpack_from("<II", entry, 8)
        if (status, partition_type, start, sectors) != (0x80, 0xEF, 2048, 4194304):
            raise ValueError("Unexpected collector partition layout")
        if any(mbr[462:510]):
            raise ValueError("Unexpected additional MBR partitions")
        if os.path.getsize(path) != (start + sectors) * 512:
            raise ValueError("Image size does not match the partition")

        image.seek(start * 512)
        boot = image.read(512)
        if boot[510:512] != b"\x55\xaa":
            raise ValueError("Missing FAT boot sector signature")
        bytes_per_sector = struct.unpack_from("<H", boot, 11)[0]
        fat16_size = struct.unpack_from("<H", boot, 22)[0]
        fat32_size = struct.unpack_from("<I", boot, 36)[0]
        if bytes_per_sector != 512 or fat16_size != 0 or fat32_size == 0:
            raise ValueError("Expected a FAT32 filesystem")
        if boot[71:82] != b"OPCOREBOOT ":
            raise ValueError("Unexpected FAT volume label")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    args = parser.parse_args()
    try:
        verify(args.image)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"Image validation failed: {error}\n")
    print("Collector image layout verified")
