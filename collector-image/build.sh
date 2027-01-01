#!/bin/sh
set -eu
# Host entry point. All partitioning happens inside a regular output file in
# Docker; this script never opens a host block device.
if [ "$#" -ne 3 ]; then
  echo "Usage: $0 MSHELL-alpine-partition.tar.gz Hardware-Sniffer-directory output.img" >&2
  exit 2
fi
asset=$(realpath "$1")
sniffer=$(realpath "$2")
out_dir=$(CDPATH='' cd -- "$(dirname "$3")" && pwd)
out="$out_dir/$(basename "$3")"
root=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
opcore=$(CDPATH='' cd -- "$root/.." && pwd)
# The release tag can be moved upstream. Refuse a different asset until its
# contents and checksum have been reviewed and the pin deliberately updated.
expected=d1c1518d8aeef5359c854136ffd0db0eecd382796dd21f6efedd79b0b0f8f79f
if command -v sha256sum >/dev/null 2>&1; then
  actual=$(sha256sum "$asset" | cut -d' ' -f1)
else
  actual=$(shasum -a 256 "$asset" | cut -d' ' -f1)
fi
[ "$actual" = "$expected" ] || { echo "Unexpected MSHELL asset SHA-256: $actual" >&2; exit 1; }
[ -f "$sniffer/Hardware-Sniffer-CLI.py" ] || { echo 'Hardware-Sniffer checkout missing' >&2; exit 1; }
mkdir -p "$(dirname "$out")"
[ ! -e "$out" ] || { echo "Refusing to overwrite $out" >&2; exit 1; }
# Run the amd64 build even on ARM hosts. The input mounts are read-only;
# only the output directory is writable. Existing images are never overwritten.
docker run --rm --platform linux/amd64 -v "$asset:/input/asset.tar.gz:ro" -v "$sniffer:/input/sniffer:ro" -v "$root:/input/build:ro" -v "$opcore:/input/opcore:ro" -v "$(dirname "$out"):/output" -e OUTPUT_NAME="$(basename "$out")" alpine:3.24 sh /input/build/build-in-container.sh
