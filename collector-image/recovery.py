#!/usr/bin/env python3
"""Download Apple Recovery to the collector's FAT32 partition."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from progress import Progress

# Board IDs checked against the OpenCorePkg board database.
VERSIONS = {
    17: ("High Sierra", "10.13", "Mac-77F17D7DA9285301"),
    18: ("Mojave", "10.14", "Mac-7BA5B2D9E42DDD94"),
    19: ("Catalina", "10.15", "Mac-CFF7D910A743CAAF"),
    20: ("Big Sur", "11", "Mac-2BD1B31983FE1663"),
    21: ("Monterey", "12", "Mac-E43C1C25D4880AD6"),
    22: ("Ventura", "13", "Mac-B4831CEBD52A0C4C"),
    23: ("Sonoma", "14", "Mac-827FAC58A8FDFA22"),
    24: ("Sequoia", "15", "Mac-937A206F2EE63C01"),
    25: ("Tahoe", "26", "Mac-27AD2F918AE68F61"),
}
MARKER = ".opcore-recovery-managed.json"
TOOL = Path(__file__).resolve().parent / "macrecovery" / "macrecovery.py"


def download(version, boot):
    if version not in VERSIONS:
        raise ValueError(f"No recovery board ID for Darwin {version}")
    name, release, board = VERSIONS[version]
    # Apple returns a different recovery product for Tahoe with the default mode.
    os_type = "latest" if version == 25 else "default"
    if not (boot / "vmlinuz-lts").is_file() or not (boot / "EFI/OC/OpenCore.efi").is_file():
        raise ValueError("Collector boot partition or installed OpenCore EFI is missing")
    target = boot / "com.apple.recovery.boot"
    if target.exists() and not (target / MARKER).is_file():
        raise ValueError("Existing recovery folder is not managed by this tool")

    print(f"Selected macOS Recovery: macOS {name} ({release})", flush=True)
    print("Downloading and writing recovery. Do not unplug the USB until completion.", flush=True)
    stage = Path(tempfile.mkdtemp(prefix=".recovery-stage-", dir=boot))
    backup = stage / "previous"
    installed = False
    try:
        # Let macrecovery display its native download and verification output.
        subprocess.run([sys.executable, str(TOOL), "-b", board, "-m",
                        "00000000000000000", "-os", os_type, "-n", "BaseSystem", "-o",
                        str(stage / "payload"), "download"], check=True)
        payload = stage / "payload"
        if not all((payload / name).is_file() and (payload / name).stat().st_size
                   for name in ("BaseSystem.dmg", "BaseSystem.chunklist")):
            raise ValueError("Recovery download did not produce the expected files")
        (payload / MARKER).write_text(json.dumps(
            {"darwin_major": version, "board_id": board, "os_type": os_type}, indent=2) + "\n")
        with Progress("Flushing recovery files to USB") as progress:
            os.sync()
            if target.exists():
                target.rename(backup)
            try:
                payload.rename(target)
            except OSError:
                if backup.exists():
                    backup.rename(target)
                raise
            installed = True
            progress.update("Saving recovery directory changes")
            os.sync()
            if backup.exists():
                shutil.rmtree(backup)
            shutil.rmtree(stage)
            progress.update("Finishing USB writes")
            os.sync()
    finally:
        # Keep the previous recovery if a failed rename prevented restoring it.
        if stage.exists() and not backup.exists():
            shutil.rmtree(stage, ignore_errors=True)
        elif stage.exists() and not installed:
            print(f"Previous recovery preserved at {stage}", file=sys.stderr)
    print("Apple Recovery saved to com.apple.recovery.boot.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--boot", type=Path, default=Path("/mnt/boot"))
    parser.add_argument("--selection", required=True, type=Path)
    args = parser.parse_args()
    try:
        selection = json.loads(args.selection.read_text())
        version = int(str(selection["darwin_version"]).split(".")[0])
        download(version, args.boot)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        print(f"Recovery setup failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
