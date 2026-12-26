"""Capture actual UEFI/GRUB menus from a raw collector image using QEMU."""
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time

OUT = Path("/output")
IMAGE = Path("/input.img")


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


def capture(image, label, root):
    vars_file = root / (label + "-vars.fd")
    shutil.copyfile("/usr/share/OVMF/OVMF_VARS.fd", vars_file)
    qmp_path = root / (label + ".sock")
    serial = OUT / (label + "-serial.log")
    cmd = ["qemu-system-x86_64", "-machine", "q35,accel=tcg", "-cpu", "max",
           "-m", "1536", "-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd",
           "-drive", f"if=pflash,format=raw,file={vars_file}", "-drive",
           f"if=none,id=stick,format=raw,readonly=on,file={image}", "-device", "qemu-xhci",
           "-device", "usb-storage,drive=stick", "-display", "none", "-serial", f"file:{serial}",
           "-qmp", f"unix:{qmp_path},server=on,wait=off", "-net", "none", "-no-reboot"]
    process = subprocess.Popen(cmd)
    try:
        for _ in range(100):
            if qmp_path.exists():
                break
            if process.poll() is not None:
                raise RuntimeError("QEMU exited before opening QMP")
            time.sleep(0.1)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.connect(str(qmp_path))
            stream = sock.makefile("rwb", buffering=0)
            json.loads(stream.readline())

            def qmp(execute, arguments=None):
                request = {"execute": execute}
                if arguments:
                    request["arguments"] = arguments
                stream.write(json.dumps(request).encode() + b"\n")
                while True:
                    response = json.loads(stream.readline())
                    if "error" in response:
                        raise RuntimeError(response["error"])
                    if "return" in response:
                        return response["return"]

            qmp("qmp_capabilities")
            last = None
            end = time.monotonic() + 50
            index = 0
            temp = root / "screen.ppm"
            while time.monotonic() < end:
                qmp("screendump", {"filename": str(temp)})
                data = temp.read_bytes()
                digest = hashlib.sha256(data).digest()
                if digest != last:
                    (OUT / f"{label}-{index:02d}.ppm").write_bytes(data)
                    index += 1
                    last = digest
                if serial.exists() and b"Booting `" in serial.read_bytes():
                    time.sleep(1)
                    break
                time.sleep(0.25)
            print(f"{label}: captured {index} screens; serial bytes {serial.stat().st_size if serial.exists() else 0}")
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        capture(IMAGE, "fresh", root)
        image = root / "enabled.img"
        run("cp", "--sparse=always", str(IMAGE), str(image))
        fat = f"{image}@@1048576"
        run("mmd", "-i", fat, "::/EFI/OC")
        dummy = root / "dummy"
        dummy.write_text("simulation")
        for dest in ("::/EFI/.opcore-multiboot-enabled", "::/EFI/OC/.opcore-collector-managed",
                     "::/EFI/OC/Bootstrap.efi", "::/EFI/OC/OpenCore.efi", "::/EFI/OC/config.plist"):
            run("mcopy", "-i", fat, str(dummy), dest)
        capture(image, "enabled", root)


if __name__ == "__main__":
    main()
