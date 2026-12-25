import importlib.util
from pathlib import Path
import plistlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "multiboot", Path(__file__).resolve().parents[1] / "collector-image" / "multiboot.py"
)
multiboot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(multiboot)


class MultibootTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.boot = root / "boot"
        self.results = root / "results"
        (self.boot / "EFI/BOOT").mkdir(parents=True)
        (self.boot / "EFI/BOOT/BOOTX64.EFI").write_bytes(b"grub")
        for name in ("vmlinuz-lts", "initramfs-collector.gz"):
            (self.boot / name).touch()
        oc = self.results / "EFI/OC"
        oc.mkdir(parents=True)
        (oc / "OpenCore.efi").write_bytes(b"opencore")
        (oc / "config.plist").write_bytes(plistlib.dumps({"Misc": {}}))
        (self.results / ".build-complete").touch()
        (self.results / "EFI/BOOT").mkdir()
        (self.results / "EFI/BOOT/BOOTx64.efi").write_bytes(b"bootstrap")

    def test_install_and_replace(self):
        self.assertIsNone(multiboot.install(self.results, self.boot))
        target = self.boot / "EFI/OC"
        self.assertTrue((target / multiboot.MARKER).exists())
        self.assertEqual((target / "Bootstrap.efi").read_bytes(), b"bootstrap")
        self.assertEqual((self.boot / "EFI/BOOT/BOOTX64.EFI").read_bytes(), b"grub")
        backup = multiboot.install(self.results, self.boot)
        self.assertTrue((backup / "OpenCore.efi").exists())

    def test_refuses_unmanaged(self):
        target = self.boot / "EFI/OC"
        target.mkdir()
        (target / "user-file").touch()
        with self.assertRaises(ValueError):
            multiboot.install(self.results, self.boot)
        self.assertTrue((target / "user-file").exists())

    def test_refuses_incomplete_and_invalid(self):
        (self.results / ".build-complete").unlink()
        with self.assertRaises(ValueError):
            multiboot.install(self.results, self.boot)
        (self.results / ".build-complete").touch()
        (self.results / "EFI/OC/config.plist").write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            multiboot.install(self.results, self.boot)
        self.assertFalse((self.boot / "EFI/OC").exists())


if __name__ == "__main__":
    unittest.main()
