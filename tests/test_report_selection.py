import unittest
from Scripts import report_selection


class ReportSelectionTests(unittest.TestCase):
    def test_keeps_rule_inputs_and_audio_controllers(self):
        report = {
            "CPU": {"Manufacturer": "Intel"},
            "Sound": {"codec": {"Controller Device ID": "8086-1234"}},
            "Network": {"wifi": {"Device ID": "8086-2723"}},
            "System Devices": {
                "audio": {"Device ID": "8086-1234", "Bus Type": "PCI"},
                "unknown name": {"Device ID": "8086-1C3A", "Bus Type": "PCI"},
                "yoga": {"Device": "LEN0068", "Bus Type": "ACPI"},
                "irrelevant": {"Device ID": "1234-5678", "Bus Type": "PCI"},
                "router": {"Bus Type": "PCI"},
            }
        }
        yoga_id = next(iter(report_selection.pci_data.YogaHIDs))
        report["System Devices"]["yoga"]["Device"] = yoga_id
        result = report_selection.select_for_efi(report)
        self.assertEqual(set(result["System Devices"]), {"audio", "unknown name", "yoga"})
        self.assertEqual(result["Network"], report["Network"])
        result["CPU"]["Manufacturer"] = "changed"
        self.assertEqual(report["CPU"]["Manufacturer"], "Intel")
        self.assertIn("irrelevant", report["System Devices"])

    def test_keeps_usb4_name_used_by_configuration(self):
        report = {"System Devices": {"USB4 Host Router": {"Bus Type": "PCI"}}}
        self.assertIn("USB4 Host Router", report_selection.select_for_efi(report)["System Devices"])

    def test_kext_view_uses_codec_and_controller_rules(self):
        codec_id = next(iter(report_selection.codec_layouts.data))
        usb_id = report_selection.pci_data.UnsupportedUSBControllerIDs[0][0]
        report = {
            "Sound": {"codec": {"Device ID": codec_id}, "bluetooth": {"Device ID": "8087-0029"}},
            "USB Controllers": {"needed": {"Device ID": usb_id}, "other": {"Device ID": "1234-5678"}},
            "System Devices": {"other": {"Bus Type": "PCI", "Device ID": "1234-5678"}},
            "Input": {"keyboard": {"Bus Type": "USB", "Device ID": "1234-5678"},
                      "touchpad": {"Bus Type": "ACPI", "Device": "SYN0001", "Device Type": "I2C"}},
        }
        result = report_selection.select_for_kexts(report)
        self.assertEqual(set(result["Sound"]), {"codec"})
        self.assertEqual(set(result["USB Controllers"]), {"needed"})
        self.assertEqual(set(result["Input"]), {"touchpad"})
        self.assertEqual(result["System Devices"], {})
        self.assertIn("bluetooth", report["Sound"])
