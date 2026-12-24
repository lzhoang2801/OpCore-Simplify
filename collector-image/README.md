# Offline Hardware Collector

This standalone x86-64 UEFI image collects `Report.json` and ACPI tables without a network connection. It reuses the kernel and modloop from the MSHELL Alpine release asset, but has a separate initramfs and does not run MSHELL startup scripts or alter EFI boot entries. The UEFI executable is unsigned; firmware Secure Boot may need to be disabled. This is a collector, not a full OpCore EFI builder.

## Build with Docker Desktop

On macOS or Linux, with Docker Desktop running:

```sh
./collector-image/build.sh /path/to/alpine-partition.tar.gz /path/to/Hardware-Sniffer /path/to/new-collector.img
```

The MSHELL asset must have SHA-256 `d1c1518d8aeef5359c854136ffd0db0eecd382796dd21f6efedd79b0b0f8f79f`. The build includes the *working tree* of Hardware-Sniffer, including uncommitted changes. Review it first. The builder needs network access to install Alpine 3.24 packages; the resulting image does not. Package versions are recorded in `package-manifest.txt`, and included sniffer file hashes in `build-info.txt`. Alpine 3.24 is selected, but package versions and the Docker tag are not pinned, so rebuilds are not byte reproducible.

Write the raw image to a spare USB drive using an image-writing tool, taking care to select the correct device; writing replaces its contents. Boot it in UEFI mode on the target computer. The image finds its `OPCOREBOOT` partition, loads matching drivers, collects the report, and saves each run under `Reports/Report-N/`. Wait for the success message and power off before removing the USB drive. Select `Report.json` and then its sibling `ACPI` directory in the compatible OpCore-Simplify checkout. If collection fails, inspect `collection.log` in that report directory.

The image mounts only the matching collector partition for report storage; it does not format or mount target disks. It may initialize drivers for enumerated devices. Linux may discover different devices or ACPI tables depending on firmware, drivers, BIOS settings, and boot mode. No report produced in a VM describes its host hardware. Inspect reports before sharing them.

The image requires a compatible x86-64 UEFI machine, bootable USB storage, and sufficient RAM for an initramfs and module loading. It includes a full Alpine LTS module/firmware image and is not a minimal ISO. Legacy BIOS boot is not supported. Actual device compatibility and the required RAM depend on the system and must be validated on hardware. A VM boot test is not a substitute for a physical test.
