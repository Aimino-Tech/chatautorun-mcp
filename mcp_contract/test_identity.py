"""Stable Chrome identity and native host registration regression tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp_contract.local.identity import (
    EXTENSION_ID,
    EXTENSION_PUBLIC_KEY,
    V2081_DEV_EXTENSION_ID,
    AIMINO_BUILD_IDS,
    extension_id_from_public_key,
    resolve_extension_id,
)
from mcp_contract.local.install import HOST, install


class ExtensionIdentityTests(unittest.TestCase):
    def test_public_key_derives_the_pinned_chrome_id(self):
        self.assertEqual(extension_id_from_public_key(), EXTENSION_ID)
        self.assertEqual(len(EXTENSION_ID), 32)

    def test_installer_defaults_to_pinned_id(self):
        self.assertEqual(resolve_extension_id(), EXTENSION_ID)
        self.assertEqual(resolve_extension_id(EXTENSION_ID), EXTENSION_ID)

    def test_installer_rejects_path_derived_or_stale_ids_by_default(self):
        for stale in (
            "hedkpbfigojhkahiehaceollnimeaoaf",
            "lodbnoffnhiopealdakgchdgelfchpil",
            V2081_DEV_EXTENSION_ID,
        ):
            with self.assertRaisesRegex(ValueError, EXTENSION_ID):
                resolve_extension_id(stale)
            self.assertEqual(resolve_extension_id(stale, allow_custom=True), stale)

    def test_v2081_dev_identity_is_explicitly_known_but_not_the_default(self):
        self.assertIn(V2081_DEV_EXTENSION_ID, AIMINO_BUILD_IDS)
        self.assertEqual(len(AIMINO_BUILD_IDS), 4)
        with self.assertRaisesRegex(ValueError, EXTENSION_ID):
            resolve_extension_id(V2081_DEV_EXTENSION_ID)
        self.assertEqual(
            resolve_extension_id(V2081_DEV_EXTENSION_ID, allow_custom=True),
            V2081_DEV_EXTENSION_ID,
        )

    def test_installer_writes_matching_native_host_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / "runtime"
            native_config = root / "native-host"
            launcher = root / "sb11-native"
            launcher.write_text("test launcher", encoding="utf-8")
            launcher.chmod(0o700)
            with patch("mcp_contract.local.install.register") as register:
                install(
                    runtime=runtime,
                    config_dir=native_config,
                    launcher=launcher,
                    replace=True,
                )
            expected_origin = "chrome-extension://" + EXTENSION_ID + "/"
            manifest = json.loads((runtime / (HOST + ".json")).read_text())
            runtime_config = json.loads((runtime / "config.json").read_text())
            self.assertEqual(manifest["allowed_origins"], [expected_origin])
            self.assertEqual(runtime_config["origin"], expected_origin)
            register.assert_called_once_with(runtime / (HOST + ".json"), native_config, True)


if __name__ == "__main__":
    unittest.main()
