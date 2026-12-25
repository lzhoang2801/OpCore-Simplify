"""Simulate EFI and recovery writes on a copy of the single-partition image."""
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, "/collector")
import recovery
import multiboot


def command(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def main():
    with tempfile.TemporaryDirectory(prefix="opcore-simulation-") as tmp:
        root = Path(tmp)
        image = root / "usb.img"
        command("cp", "--sparse=always", "/input.img", str(image))
        loop = command("losetup", "--find", "--show", "--partscan", str(image),
                       capture_output=True, text=True).stdout.strip()
        mount = root / "boot"
        mount.mkdir()
        mounted = False
        try:
            name = Path(loop).name
            backing = (Path("/sys/class/block") / name / "loop/backing_file").read_text().strip()
            if Path(backing).resolve() != image.resolve():
                raise RuntimeError("Refusing to use a loop device outside the simulation")
            partition = name + "p1"
            major, minor = map(int, (Path("/sys/class/block") / partition / "dev").read_text().split(":"))
            device = Path("/dev") / partition
            if not device.exists():
                os.mknod(device, 0o060000 | 0o600, os.makedev(major, minor))
            command("mount", "-t", "vfat", str(device), str(mount))
            mounted = True
            results = root / "results"
            (results / "EFI/OC").mkdir(parents=True)
            (results / "EFI/BOOT").mkdir()
            (results / ".build-complete").touch()
            (results / "EFI/OC/OpenCore.efi").write_bytes(b"opencore")
            (results / "EFI/OC/config.plist").write_bytes(plistlib.dumps({}))
            (results / "EFI/BOOT/BOOTx64.efi").write_bytes(b"bootstrap")
            fake = root / "fake_macrecovery.py"
            fake.write_text(
                "import pathlib, sys\n"
                "p = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
                "p.mkdir(parents=True)\n"
                "(p / 'BaseSystem.dmg').write_bytes(b'simulated recovery')\n"
                "(p / 'BaseSystem.chunklist').write_bytes(b'simulated chunklist')\n")
            multiboot.install(results, mount)
            with patch.object(recovery, "TOOL", fake):
                recovery.download(25, mount)
                recovery.download(24, mount)
            assert (mount / "EFI/OC/OpenCore.efi").is_file()
            assert (mount / "com.apple.recovery.boot/BaseSystem.dmg").is_file()
            print("Single partition EFI and recovery simulation completed")
        finally:
            if mounted:
                command("umount", str(mount))
            subprocess.run(["losetup", "--detach", loop], check=False)


if __name__ == "__main__":
    main()
