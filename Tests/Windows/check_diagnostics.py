import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Windows"))
from diagnostics import Event, Failure, Journal
from tunnelguard_windows import App, Firewall, WAIT_FAILED, WAIT_TIMEOUT


class DiagnosticsTest(unittest.TestCase):
    def test_export_captures_native_code_without_exception_details(self):
        payload = "https://private.example/config?token=SYNTHETIC_SECRET"
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            journal = Journal(folder / "Logs", "0.1.2")
            self.addCleanup(journal.close)
            try:
                raise subprocess.CalledProcessError(37, [payload], output=payload)
            except subprocess.CalledProcessError as cause:
                try:
                    raise Failure(Event.LAUNCH_FAILED) from cause
                except Failure as error:
                    journal.record(Event.LAUNCH_FAILED, error)
            cert_error = ssl.SSLCertVerificationError(payload)
            cert_error.verify_code = 23
            journal.record(Event.NETWORK_FAILED, cert_error)
            journal.record(Event.WFP_BLOCK_FAILED, Failure(Event.WFP_BLOCK_FAILED, 183))
            journal.handler.flush()
            self.assertNotIn(payload, journal.path.read_text(encoding="utf-8"))
            # Older local records can have extra fields. Export only approved fields.
            with journal.path.open("a", encoding="utf-8") as log:
                log.write(json.dumps({"utc": "2026-11-29T00:00:00Z", "version": "0.1.2",
                                      "event": "ready", "payload": payload}) + "\n")
                log.write("malformed record\n")
            output = folder / "export.jsonl"
            journal.export(output)
            contents = output.read_text(encoding="utf-8")
            self.assertNotIn("SYNTHETIC_SECRET", contents)
            self.assertNotIn("malformed", contents)
            entries = [json.loads(line) for line in contents.splitlines()]
            self.assertEqual([(e.get("error"), e.get("code")) for e in entries],
                             [("process_exit", 37), ("tls_certificate", 23), ("windows", 183), (None, None)])
            with self.assertRaises(OSError):
                journal.export(journal.path)
            journal.close()

    def test_rotation_and_memory_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            journal = Journal(folder / "Logs", "0.1.2")
            try:
                journal.handler.maxBytes = 300
                for _ in range(40):
                    journal.record(Event.READY)
                self.assertTrue(journal.path.with_suffix(".jsonl.2").is_file())
                self.assertFalse(journal.path.with_suffix(".jsonl.3").exists())
            finally:
                journal.close()
            unavailable = folder / "unavailable"
            unavailable.write_text("file")
            journal = Journal(unavailable, "0.1.2")
            self.assertTrue(journal.storage_failed)
            journal.record(Event.READY)
            output = folder / "fallback.jsonl"
            journal.export(output)
            self.assertEqual(json.loads(output.read_text())["event"], "ready")

    def test_invalid_existing_settings_are_recoverable(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            settings = folder / "windows-preview.json"
            journal = Journal(folder / "Logs", "0.1.2")
            try:
                app = Mock(settings=settings, journal=journal)
                settings.write_text("[]")
                self.assertEqual(App.load_settings(app), {})
                self.assertEqual(journal.recent(1)[0]["event"], "settings_invalid")
                settings.write_text('{"interface": "10", "ipv4": null}')
                self.assertEqual(App.load_settings(app), {"interface": "10"})
            finally:
                journal.close()

    def test_wait_failure_is_not_a_normal_exit(self):
        firewall = Firewall.__new__(Firewall)
        firewall.kernel = Mock()
        firewall.kernel.WaitForSingleObject.return_value = WAIT_TIMEOUT
        self.assertTrue(firewall.process_active(wintypes.HANDLE(1)))
        firewall.kernel.WaitForSingleObject.return_value = WAIT_FAILED
        with patch.object(ctypes, "get_last_error", return_value=6, create=True):
            with self.assertRaises(Failure) as failure:
                firewall.process_active(wintypes.HANDLE(1))
        self.assertEqual((failure.exception.event, failure.exception.code), (Event.PROCESS_WAIT_FAILED, 6))
        firewall.kernel.WaitForSingleObject.return_value = 0
        self.assertFalse(firewall.process_active(wintypes.HANDLE(1)))

        def failed_exit(_process, code):
            ctypes.cast(code, ctypes.POINTER(wintypes.DWORD))[0] = 17
            return True

        firewall.kernel.GetExitCodeProcess.side_effect = failed_exit
        with self.assertRaises(Failure) as failure:
            firewall.process_active(wintypes.HANDLE(1))
        self.assertEqual((failure.exception.event, failure.exception.code), (Event.PROCESS_EXIT_FAILED, 17))

    def test_revoke_failure_exits_to_remove_the_dynamic_session(self):
        app = Mock()
        permit = wintypes.HANDLE(2)
        app.firewall.close.side_effect = [6, 6]
        with patch("tunnelguard_windows.os._exit", side_effect=SystemExit(1)) as exit_process:
            with self.assertRaises(SystemExit):
                App.revoke_permit(app, permit)
        exit_process.assert_called_once_with(1)
        event, error = app.journal.record.call_args.args
        self.assertEqual((event, error.code), (Event.WFP_REVOKE_FAILED, 6))


if __name__ == "__main__":
    unittest.main()
