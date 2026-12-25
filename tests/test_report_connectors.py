import unittest
from Scripts.report_validator import ReportValidator


class ConnectorTests(unittest.TestCase):
    def test_linux_aliases_in_existing_reports(self):
        validator = ReportValidator()
        rule = {"type": str, "pattern": validator.PATTERNS["connector_type"]}
        for raw, expected in (("HDMI-A", "HDMI"), ("HDMI-B", "HDMI"),
                              ("DVI-D", "DVI"), ("DVI-I", "DVI"), ("eDP", "eDP")):
            with self.subTest(raw=raw):
                self.assertEqual(validator._validate_node(raw, rule, "Connector Type"), expected)
        self.assertEqual(validator.errors, [])

    def test_unknown_connector_still_rejected(self):
        validator = ReportValidator()
        rule = {"type": str, "pattern": validator.PATTERNS["connector_type"]}
        self.assertIsNone(validator._validate_node("invalid", rule, "Connector Type"))
        self.assertTrue(validator.errors)
