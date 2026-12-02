import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "native", Path(__file__).resolve().parents[1] / "Scripts/tunnelguard-native.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
control = native.control


class VPNDiscoveryTest(unittest.TestCase):
    def test_suggests_only_one_known_client_for_both_probe_routes(self):
        cases = [
            (("utun8", "utun8"), {"Throne": "utun8", "Happ": "utun9"}, "Throne"),
            (("utun9", "utun9"), {"Throne": "utun8", "Happ": "utun9"}, "Happ"),
            (("utun8", "utun9"), {"Throne": "utun8", "Happ": "utun9"}, None),
            (("utun8", None), {"Throne": "utun8"}, None),
            (("en0", "en0"), {"Throne": "utun8"}, None),
            (("utun8", "utun8"), {"Throne": "utun8", "Happ": "utun8"}, None),
        ]
        for routes, choices, expected in cases:
            with self.subTest(routes=routes, choices=choices), \
                 patch.object(native.guard, "route_interface", side_effect=routes):
                self.assertEqual(control.suggested_vpn(native.guard, choices), expected)
        with patch.object(native.guard, "route_interface", side_effect=OSError):
            self.assertIsNone(control.suggested_vpn(native.guard, {"Throne": "utun8"}))


class EmergencyTest(unittest.TestCase):
    def test_pause_and_resume_do_not_reauthorize_an_old_proxy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.multiple(control, SUPPORT=root, STATE=root / "state", CODE_LOCK=root / "lock"):
                initial, _ = control.access_state()
                control.require_access(initial)
                with control.code_session():
                    self.assertTrue(control.code_active())
                self.assertFalse(control.code_active())
                control.set_access(True)
                with self.assertRaises(OSError):
                    control.require_access(initial)
                control.set_access(False)
                with self.assertRaises(OSError):
                    control.require_access(initial)
                current, _ = control.access_state()
                control.require_access(current)
                control.STATE.write_text("damaged")
                with self.assertRaises(OSError):
                    control.require_access(current)


    def test_panic_latches_before_desktop_stop_even_if_stop_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def confirm_latch():
                self.assertTrue(control.access_state()[1])
                raise OSError("synthetic failure")

            with patch.multiple(control, SUPPORT=root, STATE=root / "state"), \
                 patch.object(control, "stop_desktop", side_effect=confirm_latch):
                with self.assertRaises(OSError):
                    control.cli(native.guard, native.run, ["panic"])
                self.assertTrue(control.access_state()[1])
                with self.assertRaises(OSError):
                    control.cli(native.guard, native.run, ["launch-code", "--expected-egress", "8.8.8.8"])


if __name__ == "__main__":
    unittest.main()
