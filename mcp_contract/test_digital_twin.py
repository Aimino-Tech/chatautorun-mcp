"""Orchestration regressions; these do not replace the real browser gate."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mcp_contract.digital_twin import main


class DigitalTwinRunnerTest(unittest.TestCase):
    def test_missing_companion_is_not_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as exc, patch("sys.stderr"):
                main(["--sb11-root", d])
            self.assertEqual(exc.exception.code, 2)

    def test_zero_repetitions_is_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as exc, patch("sys.stderr"):
                main(["--sb11-root", d, "--repeat", "0"])
            self.assertEqual(exc.exception.code, 2)
