#!/usr/bin/env python3
"""Optionally install a completed OpenCore build alongside the collector."""
import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
from progress import sync_with_status

MARKER = ".opcore-collector-managed"


def validate(root):
    for name in ("OpenCore.efi", "config.plist"):
        path = root / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or empty {name}")
    with (root / "config.plist").open("rb") as f:
        if not isinstance(plistlib.load(f), dict):
            raise ValueError("Invalid OpenCore config")


def install(results, boot):
    if not (results / ".build-complete").is_file():
        raise ValueError("EFI build is incomplete")
    source = results / "EFI" / "OC"
    validate(source)
    bootstrap = results / "EFI" / "BOOT" / "BOOTx64.efi"
    if not bootstrap.is_file() or not bootstrap.stat().st_size:
        raise ValueError("OpenCore bootstrap is missing")
    if not (boot / "vmlinuz-lts").is_file() or not (boot / "initramfs-collector.gz").is_file():
        raise ValueError("Collector boot files are missing")
    parent = boot / "EFI"
    if not (parent / "BOOT" / "BOOTX64.EFI").is_file():
        raise ValueError("Collector EFI loader is missing")
    target = parent / "OC"
    if target.exists() and not (target / MARKER).is_file():
        raise ValueError("Existing EFI/OC is not managed by this tool; leaving it unchanged")
    stage = Path(tempfile.mkdtemp(prefix=".oc-stage-", dir=parent))
    backup = None
    try:
        shutil.copytree(source, stage / "OC", copy_function=shutil.copyfile)
        validate(stage / "OC")
        shutil.copyfile(bootstrap, stage / "OC" / "Bootstrap.efi")
        (stage / "OC" / MARKER).write_text("OpCore collector managed installation\n")
        sync_with_status("Writing staged EFI to USB")
        if target.exists():
            backup = Path(tempfile.mkdtemp(prefix=".oc-backup-", dir=parent))
            backup.rmdir()
            target.rename(backup)
        try:
            (stage / "OC").rename(target)
        except OSError:
            if backup is not None:
                backup.rename(target)
            raise
        (parent / ".opcore-multiboot-enabled").write_text("OpenCore boot enabled\n")
        sync_with_status("Saving OpenCore boot selection to USB")
        return backup
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--boot", type=Path, default=Path("/mnt/boot"))
    args = parser.parse_args()
    try:
        answer = input("Add the completed OpenCore EFI to this USB's boot menu? [y/N]: ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer.strip().lower() not in ("y", "yes"):
        print("Multiboot unchanged. EFI remains in the report directory.")
        return 0
    try:
        backup = install(args.results, args.boot)
    except (OSError, ValueError, plistlib.InvalidFileException) as exc:
        print(f"Multiboot installation failed: {exc}", file=sys.stderr)
        return 1
    print("OpenCore added. It will be the default USB GRUB entry on reboot.")
    if backup:
        print(f"Previous managed EFI retained at {backup}")
    selection = args.results / "Selected-macOS.json"
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("recovery.py")),
                             "--boot", str(args.boot), "--selection", str(selection)])
    if result.returncode:
        print("EFI is installed. Apple Recovery setup did not complete.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
