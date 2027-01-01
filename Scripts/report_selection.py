"""Select system devices used by the current OpenCore configuration rules."""
from Scripts.datasets import pci_data, codec_layouts
import copy


def select_for_efi(report):
    """Keep hardware context and restrict System Devices to devices used by rules.

    Device names alone are insufficient for matching. Keep the full input report
    separately so a future rule can use devices omitted from this view.
    """
    selected = copy.deepcopy(report)
    controllers = {
        sound.get("Controller Device ID")
        for sound in report.get("Sound", {}).values()
        if sound.get("Controller Device ID")
    }
    relevant_ids = (
        controllers | {"8086-1C3A", "8086-1E3A"}
        | set(pci_data.ChromebookIDs)
        | set(pci_data.ThinkPadTWX30IDs)
        | set(pci_data.AMDUSB4NHIIDs)
    )
    yoga_hids = set(pci_data.YogaHIDs)
    devices = {}
    for name, device in report.get("System Devices", {}).items():
        device_id = device.get("Device ID")
        upper_name = name.upper()
        usb4 = "USB4" in upper_name and ("HOST ROUTER" in upper_name or "NHI" in upper_name)
        if (device_id in relevant_ids or
                (device.get("Bus Type") == "ACPI" and device.get("Device") in yoga_hids) or usb4):
            devices[name] = copy.deepcopy(device)
    selected["System Devices"] = devices
    return selected



def select_for_kexts(report):
    """Keep the inputs consulted by the current kernel extension rules.

    Network and storage entries retain their names and bus types because the
    rules also use those to distinguish native and external controllers.
    """
    selected = copy.deepcopy(report)
    if "Sound" in selected:
        selected["Sound"] = {
            name: device for name, device in selected["Sound"].items()
            if device.get("Device ID") in codec_layouts.data
        }
    if "System Devices" in selected:
        selected["System Devices"] = {
            name: device for name, device in selected["System Devices"].items()
            if device.get("Bus Type") == "ACPI" and device.get("Device") in pci_data.YogaHIDs
        }
    if "Input" in selected:
        selected["Input"] = {
            name: device for name, device in selected["Input"].items()
            if device.get("Device")
        }
    if "USB Controllers" in selected:
        ids = {entry[0] for entry in pci_data.UnsupportedUSBControllerIDs}
        selected["USB Controllers"] = {
            name: device for name, device in selected["USB Controllers"].items()
            if device.get("Device ID") in ids
        }
    if "SD Controller" in selected:
        selected["SD Controller"] = {
            name: device for name, device in selected["SD Controller"].items()
            if device.get("Device ID") in pci_data.RealtekCardReaderIDs
        }
    if "Biometric" in selected:
        selected["Biometric"] = {
            name: device for name, device in selected["Biometric"].items()
            if device.get("Device" if device.get("Bus Type") == "ACPI" else "Device ID")
            in pci_data.FingerprintSensorIDs
        }
    return selected
