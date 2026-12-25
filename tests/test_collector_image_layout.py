import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "verify_image", Path(__file__).resolve().parents[1] / "collector-image/verify-image.py"
)
verify_image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify_image)


class ImageLayoutTests(unittest.TestCase):
    def test_layout_and_invalid_signature(self):
        # Sparse file: exercise the real partition offsets without allocating 2 GiB.
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "collector.img"
            mbr = bytearray(512)
            mbr[446] = 0x80
            mbr[450] = 0xEF
            struct.pack_into("<II", mbr, 454, 2048, 4194304)
            mbr[510:512] = b"\x55\xaa"
            boot = bytearray(512)
            struct.pack_into("<H", boot, 11, 512)
            struct.pack_into("<I", boot, 36, 1)
            boot[71:82] = b"OPCOREBOOT "
            boot[510:512] = b"\x55\xaa"
            with path.open("wb") as image:
                image.write(mbr)
                image.seek(1048576)
                image.write(boot)
                image.truncate(2148532224)
            verify_image.verify(path)
            with path.open("r+b") as image:
                image.seek(510)
                image.write(b"\x00\x00")
            with self.assertRaisesRegex(ValueError, "MBR signature"):
                verify_image.verify(path)
