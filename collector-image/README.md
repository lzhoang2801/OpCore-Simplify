# Bootable Hardware Collector and EFI Builder

This x86-64 UEFI image collects hardware and ACPI, connects to the Internet, and launches OpCore-Simplify in the same boot session. The user reviews the macOS version and settings and selects **Build OpenCore EFI**. It reuses the kernel and modloop from the MSHELL Alpine release asset, but has a separate initramfs and does not run MSHELL startup scripts or alter firmware boot entries.

## Build with Docker Desktop

On macOS or Linux, with Docker Desktop running:

```sh
./collector-image/build.sh /path/to/alpine-partition.tar.gz /path/to/Hardware-Sniffer /path/to/new-builder.img
```

The MSHELL asset must have SHA-256 `d1c1518d8aeef5359c854136ffd0db0eecd382796dd21f6efedd79b0b0f8f79f`. The build includes the current working trees of this repository and Hardware-Sniffer, including uncommitted changes. Review them first. The builder downloads Alpine 3.24 packages. Package versions are recorded in `package-manifest.txt`, and included sniffer file hashes in `build-info.txt`. Alpine 3.24 is selected, but package versions and the Docker tag are not pinned, so rebuilds are not byte reproducible.

## Build in GitHub Actions

The optional `Build collector USB image` workflow in
`.github/workflows/collector-image.yml` runs on relevant pull requests and can
also be started manually from the Actions tab. It uses the same `build.sh`
entry point as a local build.

1. The workflow checks out the PR source and the pinned Hardware-Sniffer commit.
2. It downloads the MSHELL Alpine asset and checks its SHA-256 before building.
3. It validates the image layout and required boot files, then uploads a gzip
   image and its SHA-256 checksum as a short-lived Actions artifact.

The workflow has read-only repository permissions and does not publish a
release. Download the artifact from the completed run and verify the checksum
before writing it to a spare USB. The image is not a full offline macOS
installer. Physical boot and the generated EFI still require testing on
compatible hardware.

To update a dependency, review the upstream change and update the workflow's
`SNIFFER_SHA` or MSHELL URL and checksum. If the MSHELL kernel changes, also
update the kernel version and module paths in `build-in-container.sh` and test
the resulting image. The build uses Alpine packages from the network; package
versions can change between runs.

## Use

1. Write the raw image to a spare USB drive with an image-writing tool. **Writing replaces all existing data on the selected drive.**
2. Boot it in x86-64 UEFI mode on the target computer. The UEFI executable is unsigned; Secure Boot may need to be disabled. Legacy BIOS boot is not supported.
3. Hardware and ACPI are saved in `Reports/Report-N/`. The text interface uses a keyboard. USB and PS/2 input modules are loaded during boot, and detected input devices are recorded in `input-devices.txt`. Use the serial console entry if local keyboard input is unavailable. The builder tries wired DHCP. If connectivity is unavailable, use the menu to retry, enter an interface and WPA/WPA2 credentials for Wi-Fi, use a shell, or skip EFI generation. Hardware and driver support determine which adapters are available. Wi-Fi credentials are held in the temporary runtime filesystem.
4. Once the Internet is available, OpCore-Simplify loads the collected report and ACPI automatically. Review its hardware compatibility, macOS version and SMBIOS. Choose menu option 6 to download the required OpenCore, kext and related assets and generate EFI. Follow the displayed post-build instructions, including USB mapping where applicable.
5. After a successful build, `Reports/Report-N/Results/EFI/` contains the EFI directory. The tool asks whether to add OpenCore to this USB's boot menu. Enter `y` to install the generated `EFI/OC` alongside the existing GRUB loader. Press Enter or enter `n` to leave the boot menu unchanged.
6. After adding OpenCore, the tool displays the selected macOS release and downloads Apple Recovery into the same FAT32 partition. The single `OPCOREBOOT` partition is 2,048 MiB, starting at 1 MiB. The raw image is 2,049 MiB. Space beyond the image on a larger USB remains unallocated. `EFI/OC/` and `com.apple.recovery.boot/` share the partition root. GRUB remains at `EFI/BOOT/BOOTX64.EFI` and launches OpenCore from its managed directory.
7. Enter `r` to reboot, or press Enter to power off. After opting in, the next UEFI boot from the USB shows both Alpine and OpenCore. OpenCore becomes the default entry (index 2) with a 10-second timeout. Select either Alpine entry to run the collector again. Without opting in, Alpine remains the default. OpenCore can boot only compatible operating systems with a suitable configuration.
8. If collection fails, inspect `collection.log`. If the network or build fails, the hardware report remains available. A previously installed managed OpenCore directory is backed up under `EFI/.oc-backup-*` when replaced. An unmanaged `EFI/OC` is never overwritten.

A compatible GPU and hardware report are necessary; unsupported systems can be rejected by OpCore-Simplify. The application selects components from network sources that may change or become unavailable. The image does not contain macOS. Apple Recovery downloads are verified against their chunklist and stored as `com.apple.recovery.boot/BaseSystem.dmg` and `BaseSystem.chunklist` on `OPCOREBOOT`. Recovery normally requires Internet access to install macOS. The collector sets OpenCore HideAuxiliary to false, DmgLoading to Signed, and ScanPolicy to 0 so the signed recovery entry is visible. The board ID selects a macOS release family and Apple may serve a different point release. This does not produce a full offline macOS installer. EFI generation and recovery download do not establish that the target PC can boot or install macOS.

The multiboot option changes files on the USB and does not change UEFI NVRAM entries. The tool reuses a matching managed recovery when both files exist. For a different version, it removes the previous managed recovery before downloading to free USB space. Existing unmanaged recovery folders are refused. If downloading fails after removal, retry the download. The download and write stages display elapsed time on one line, updated every ten seconds. Linux may discover different devices or ACPI tables depending on firmware, drivers, BIOS settings and boot mode. Reports and generated EFI include machine-specific information; inspect them before sharing. The image includes a full Alpine LTS module/firmware image; actual device compatibility and RAM requirements must be validated on physical hardware. A VM's report describes the VM, not its host.

## Hardware reports

`Reports/Report-N/Report.json` retains the full hardware inventory for diagnosis. Linux
collects Bluetooth separately from audio. After a successful EFI build,
`Reports/Report-N/Results/KextReport.json` records the hardware inputs used by
the kernel extension selection rules after hardware customization.

The kext view uses the same device ID lists as OpCore-Simplify. It keeps network
and storage context used by the rules, including devices without a matching kext.
Use the full report when investigating unsupported hardware or rebuilding the
complete EFI configuration.

## Recovery sources

The macOS release to board ID mapping follows [macadmin-scripts](https://github.com/PeterSuh-Q3/macadmin-scripts), with IDs checked against OpenCorePkg's board database. The Linux workflow invokes the upstream OpenCorePkg `macrecovery.py` from commit `5a5b1c948ce4aea29d4f0c5c2e1ba1ce0da26047`. Its license and board database are included in `macrecovery/`. The chosen Darwin version is recorded in `Results/Selected-macOS.json` after the EFI build. Tahoe requests use OpenCorePkg's `-os latest` mode. The recovery marker records the board ID and request mode.
