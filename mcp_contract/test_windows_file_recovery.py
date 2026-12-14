"""Bounded Windows sharing-error retry; no permissions bypass."""
import unittest
from unittest.mock import patch
from mcp_contract.local.portable import _retry_windows_file_operation


class WindowsFileRecoveryTests(unittest.TestCase):
    def test_transient_sharing_violation(self):
        error=OSError("sharing violation")
        error.winerror=32
        with patch("mcp_contract.local.portable.sys.platform","win32"), patch("mcp_contract.local.portable.time.sleep"):
            calls=[]
            def operation():
                calls.append(1)
                if len(calls)<3:raise error
                return "ok"
            self.assertEqual(_retry_windows_file_operation(operation),"ok")
            self.assertEqual(len(calls),3)

    def test_unrelated_error_not_retried(self):
        error=OSError("invalid parameter")
        error.winerror=87
        with patch("mcp_contract.local.portable.sys.platform","win32"), patch("mcp_contract.local.portable.time.sleep") as sleep:
            with self.assertRaises(OSError):
                _retry_windows_file_operation(lambda:(_ for _ in ()).throw(error))
            sleep.assert_not_called()

    def test_persistent_sharing_error_fails_closed(self):
        error=OSError("sharing violation")
        error.winerror=32
        with patch("mcp_contract.local.portable.sys.platform","win32"), patch("mcp_contract.local.portable.time.monotonic",side_effect=[0,3]), patch("mcp_contract.local.portable.time.sleep") as sleep:
            with self.assertRaises(OSError):
                _retry_windows_file_operation(lambda:(_ for _ in ()).throw(error))
            sleep.assert_not_called()
