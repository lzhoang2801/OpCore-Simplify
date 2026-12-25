import contextlib
import io
import unittest
from unittest import mock

from Scripts import compatibility_checker, dsdt, smbios
from Scripts.datasets import kext_data


class CollectorIntegrationTests(unittest.TestCase):
    def test_linux_iasl_uses_path(self):
        instance = dsdt.DSDT.__new__(dsdt.DSDT)
        with mock.patch('Scripts.dsdt.sys.platform', 'linux'), \
             mock.patch('Scripts.dsdt.os.path.exists', return_value=False), \
             mock.patch('Scripts.dsdt.shutil.which', return_value='/usr/bin/iasl'):
            self.assertEqual(instance.check_iasl(try_downloading=False), '/usr/bin/iasl')

    def test_macserial_failure_is_not_placeholder(self):
        instance = smbios.SMBIOS.__new__(smbios.SMBIOS)
        instance.check_macserial = lambda: '/macserial'
        instance.run = lambda args: ('', 'failed', 1)
        with self.assertRaisesRegex(RuntimeError, 'macserial failed'):
            instance.generate_smbios('iMacPro1,1')

    def test_intel_gpu_without_detected_monitor_is_not_declared_unsupported(self):
        instance = compatibility_checker.CompatibilityChecker()
        instance.hardware_report = {
            'CPU': {'Processor Name': 'Intel Core i5', 'SIMD Features': 'SSE4.2, AVX2'},
            'Motherboard': {'Platform': 'Desktop'},
            'GPU': {'GPU': {'Manufacturer': 'Intel', 'Codename': 'Haswell', 'Device ID': '8086-0412'}},
        }
        instance.ocl_patched_macos_version = None
        instance.max_native_macos_version = '25.99.99'
        instance.min_native_macos_version = '17.0.0'
        with contextlib.redirect_stdout(io.StringIO()):
            instance.check_gpu_compatibility()
        self.assertNotEqual(instance.hardware_report['GPU']['GPU']['Compatibility'], (None, None))

    def test_nullethernet_has_verified_reachable_release(self):
        item = next(k for k in kext_data.kexts if k.name == 'NullEthernet')
        self.assertIn('github.com/stevezz3/', item.download_info['url'])
        self.assertEqual(item.download_info['sha256'], 'a67bfd1a3f94dc18a2deec1fd55baf11ff932231eccea842dbab186f6a7d4cec')

if __name__ == '__main__':
    unittest.main()
