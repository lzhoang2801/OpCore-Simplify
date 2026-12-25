## OpCore EFI Builder v1.0.0

Boot from an Alpine Linux USB to collect hardware and ACPI information, build OpenCore EFI, and download Apple Recovery for your selected macOS version in a single boot session. This also works on PCs without Windows installed.

### How to Use

1. Download `OpCore-EFI-Builder-v1.0.0.img.gz` and extract it.
2. Write the `.img` file to a spare USB drive using an image writing tool. On Windows, we recommend [Rufus](https://rufus.ie/). **This erases all existing data on the selected USB drive.**
3. Boot the target PC from the USB in x86-64 UEFI mode and connect to the Internet. The bootloader is unsigned, so you may need to check your Secure Boot settings.
4. In OpCore Simplify, review the macOS version and settings, then select **Build OpenCore EFI**.
5. After the build, choose to add OpenCore to the USB. The tool will download the selected macOS Recovery. Keep the USB connected until the download and USB writes finish.
6. Reboot and select OpenCore in GRUB, or wait for the default entry. Select Recovery in the OpenCore picker to start installation.

### Features

- Alpine, OpenCore EFI, and Recovery share a single 2,048 MiB FAT32 partition. Remaining space on a larger USB stays unallocated.
- Recovery is visible in the OpenCore picker by default.
- Tahoe recovery requests use `-os latest`.
- Download details are displayed during the download. USB write progress shows elapsed time every 10 seconds.

### Limitations

Apple Recovery requires an Internet connection during installation. The image does not include a full offline macOS installer. Installation depends on hardware compatibility and network availability. Apple product lookup for Tahoe, the image build, and gzip integrity were checked. A complete installation on a physical PC has yet to be confirmed for this release.

### Screenshots

The first two screens are from QEMU. The remaining images are photographs from a physical PC test using the ACPI validator fix. The original v1.0.0 image may reject ACPI paths outside `_SB`; rebuild from the updated source to include the fix.

#### 00 — GRUB boot menu

Start the hardware collector from the USB boot menu. This screen was captured in QEMU.

![GRUB boot menu](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/00-grub-boot-menu.png)

#### 01 — Collection and network

The collector saves hardware and ACPI data and verifies Internet connectivity. This screen was captured in QEMU.

![Collection and network](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/01-collection-network.png)

#### 02 — Hardware compatibility

The compatibility checker lists the detected CPU, graphics, audio, network and storage devices.

![Hardware compatibility](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/02-compatibility-check.jpg)

#### 03 — macOS version selection

Review the recommended macOS version and choose a release from the available list.

![macOS version selection](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/03-macos-selection.jpg)

#### 04 — GPU configuration

When multiple GPUs are detected, choose the combination to include in the EFI configuration.

![GPU configuration](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/04-gpu-selection.jpg)

#### 05 — Selected devices

Review the selected devices and their IDs before continuing.

![Selected devices](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/05-device-summary.jpg)

#### 06 — Builder menu

The menu shows the selected hardware report, macOS version and SMBIOS, with options to customize or build EFI.

![Builder menu](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/06-builder-menu.jpg)

#### 07 — Before using EFI

Review the displayed firmware and USB mapping steps for the generated configuration.

![Before using EFI](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/07-before-using-efi.jpg)

#### 08 — Recovery download

After adding OpenCore to the USB, the builder downloads Recovery for the selected macOS release.

![Recovery download](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/08-recovery-download.jpg)

#### 09 — Recovery saved

The download and image verification finish, followed by the USB write and Recovery save.

![Recovery saved](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/09-recovery-complete.jpg)

#### 10 — GRUB boot menu

The USB boot menu now includes the OpenCore entry.

![GRUB boot menu](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/10-grub-opencore.jpg)

#### 11 — OpenCore picker

The OpenCore picker displays the available boot entries, including the Recovery entry shown in this test.

![OpenCore picker](https://github.com/PeterSuh-Q3/OpCore-Simplify/releases/download/collector-v1.0.0/11-opencore-picker.jpg)

### 실기 및 시뮬레이션 화면

처음 두 화면은 QEMU에서 캡처했습니다. 이후 사진은 ACPI 검증기 수정본을 사용한 실제 PC 시험 화면입니다. 기존 v1.0.0 이미지는 `_SB` 밖의 ACPI 경로를 거부할 수 있어 수정된 소스로 다시 빌드해야 합니다.

#### 00 — GRUB boot menu

USB 부트 메뉴에서 하드웨어 수집기를 시작합니다.

#### 01 — Collection and network

하드웨어와 ACPI 정보를 저장하고 인터넷 연결을 확인합니다.

#### 02 — Hardware compatibility

감지된 CPU, GPU, 오디오, 네트워크, 저장장치의 호환성 결과를 확인합니다.

#### 03 — macOS version selection

추천 버전을 확인하고 목록에서 원하는 macOS를 선택합니다.

#### 04 — GPU configuration

여러 GPU가 감지되면 EFI에 포함할 조합을 선택합니다.

#### 05 — Selected devices

선택한 장치와 ID를 확인합니다.

#### 06 — Builder menu

리포트, macOS 버전, SMBIOS를 확인하고 EFI 빌드를 선택합니다.

#### 07 — Before using EFI

생성된 EFI를 사용하기 전 표시된 펌웨어 및 USB 매핑 안내를 확인합니다.

#### 08 — Recovery download

OpenCore를 USB에 추가한 후 선택한 macOS Recovery를 다운로드합니다.

#### 09 — Recovery saved

이미지 검증과 USB 기록 후 Recovery 저장이 완료됩니다.

#### 10 — GRUB boot menu

재부팅한 GRUB 메뉴에 OpenCore 항목이 추가됩니다.

#### 11 — OpenCore picker

OpenCore 피커에서 Recovery를 포함한 부팅 항목을 확인합니다.

### Files and Sources

- `OpCore-EFI-Builder-v1.0.0.img.gz` — compressed USB image
- `OpCore-EFI-Builder-v1.0.0-SHA256SUMS.txt` — SHA-256 checksums for the compressed and raw images
- OpCore-Simplify: `67bfd58550846099a27ad48b39f9209a755c5f83`
- Hardware-Sniffer: `f460c9ce796b839999dc0fd320ec9973aeb08c9b`
- MSHELL Alpine asset SHA-256: `d1c1518d8aeef5359c854136ffd0db0eecd382796dd21f6efedd79b0b0f8f79f`

See the [collector image guide](https://github.com/PeterSuh-Q3/OpCore-Simplify/blob/67bfd58550846099a27ad48b39f9209a755c5f83/collector-image/README.md) for build and usage instructions.

---

## 한국어

## OpCore EFI Builder v1.0.0

Alpine Linux USB로 부팅해 하드웨어와 ACPI를 수집하고, 선택한 macOS 버전에 맞춰 OpenCore EFI와 Apple Recovery를 한 번의 부팅에서 준비합니다. Windows가 설치되지 않은 PC에서도 사용할 수 있습니다.

### 사용 방법

1. `OpCore-EFI-Builder-v1.0.0.img.gz`를 내려받아 압축을 풉니다.
2. 이미지 기록 도구로 여분의 USB에 `.img`를 기록합니다. Windows에서는 [Rufus](https://rufus.ie/)를 추천합니다. **선택한 USB의 기존 데이터가 삭제됩니다.**
3. 대상 PC에서 USB를 x86-64 UEFI 모드로 부팅하고 인터넷에 연결합니다. 서명되지 않은 부트로더이므로 Secure Boot 설정을 확인해야 할 수 있습니다.
4. OpCore Simplify에서 macOS 버전과 설정을 확인한 뒤 **Build OpenCore EFI**를 선택합니다.
5. EFI 생성 후 USB에 OpenCore를 추가하도록 선택하면 해당 macOS Recovery를 내려받습니다. 다운로드와 USB 기록이 끝날 때까지 USB를 연결해 둡니다.
6. 재부팅 후 GRUB에서 OpenCore를 선택하거나 기본 선택을 기다립니다. OpenCore 메뉴에서 Recovery를 선택해 설치를 진행합니다.

### 구성과 변경 사항

- 2,048 MiB FAT32 단일 파티션에 Alpine, OpenCore EFI, Recovery를 저장합니다. 큰 USB의 나머지 공간은 미할당 상태로 남습니다.
- Recovery를 OpenCore 목록에 표시하도록 설정합니다.
- Tahoe 복구 요청에 `-os latest`를 사용합니다.
- 다운로드 상세 진행률을 표시하고 USB 기록 단계에는 10초 간격으로 경과 시간을 표시합니다.

### 제한 사항

Apple Recovery는 설치 과정에서 인터넷 연결이 필요합니다. 전체 macOS 오프라인 설치 이미지는 포함되지 않습니다. 하드웨어 호환성과 네트워크 상태에 따라 설치가 실패할 수 있습니다. Tahoe 요청에 대한 Apple 제품 조회와 이미지 빌드 및 gzip 무결성 확인을 진행했습니다. 이 릴리스의 실제 PC 설치 완료까지 확인하지는 못했습니다.

### 파일 및 소스

- `OpCore-EFI-Builder-v1.0.0.img.gz` — 압축된 USB 이미지
- `OpCore-EFI-Builder-v1.0.0-SHA256SUMS.txt` — 압축본과 원본의 SHA-256
- OpCore-Simplify: `67bfd58550846099a27ad48b39f9209a755c5f83`
- Hardware-Sniffer: `f460c9ce796b839999dc0fd320ec9973aeb08c9b`
- MSHELL Alpine 자산 SHA-256: `d1c1518d8aeef5359c854136ffd0db0eecd382796dd21f6efedd79b0b0f8f79f`

빌드와 사용 방법은 [collector-image 안내](https://github.com/PeterSuh-Q3/OpCore-Simplify/blob/67bfd58550846099a27ad48b39f9209a755c5f83/collector-image/README.md)를 참조하세요.
