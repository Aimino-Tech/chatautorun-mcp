"""Actual installed CLI processes and filesystem, isolated from the user's home."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mcp_contract.local.identity import EXTENSION_ID, AIMINO_BUILD_IDS
from mcp_contract.local.install import HOST


@unittest.skipUnless(sys.platform=="linux","Linux isolated registration; Windows registry separately tested")
class CliFunctionalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="mcp-cli-")
        self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name)
        self.runtime=self.home/".local/share/sb11-mcp-portable"
        self.reg=self.home/".config/google-chrome/NativeMessagingHosts"
        self.env=dict(os.environ,HOME=str(self.home))

    def run_cli(self,module,*args,ok=True):
        result=subprocess.run([sys.executable,"-m","mcp_contract.local."+module,*args],
                              env=self.env,capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode==0,ok,(module,args,result.stdout,result.stderr))
        return result

    def install(self,*args,ok=True):
        result=self.run_cli("install",*args,ok=ok)
        return json.loads(result.stdout) if ok else result

    def test_install_idempotence_migration_and_real_diagnostics(self):
        self.install()
        cfg=self.runtime/"config.json"
        reg=self.reg/(HOST+".json")
        old=cfg.read_bytes()
        manifest=reg.read_bytes()
        self.assertEqual(json.loads(manifest)["allowed_origins"],["chrome-extension://"+EXTENSION_ID+"/"])
        self.assertEqual(cfg.stat().st_mode & 0o777,0o600)
        self.install("--client","vscode")
        self.assertEqual(cfg.read_bytes(),old)
        self.assertEqual(reg.read_bytes(),manifest)
        self.install("--allow-aimino-builds",ok=False)
        self.assertEqual(cfg.read_bytes(),old)
        self.assertEqual(reg.read_bytes(),manifest)
        self.install("--allow-aimino-builds","--replace")
        new=json.loads(cfg.read_bytes())
        self.assertNotEqual(new["key"],json.loads(old)["key"])
        self.assertEqual(set(json.loads(reg.read_bytes())["allowed_origins"]),
                         {"chrome-extension://"+x+"/" for x in AIMINO_BUILD_IDS})
        diag=self.run_cli("check","diagnose")
        out=json.loads(diag.stdout)
        self.assertEqual(out["config"],"ok")
        self.assertTrue(out["native_executable"] and out["manifest_origin_matches"])
        self.assertFalse(out["endpoint_present"])
        self.assertNotEqual(out["transport"],"connected")
        self.assertNotIn(new["key"],diag.stdout)
        disconnected=self.run_cli("check","status",ok=False)
        self.assertFalse(json.loads(disconnected.stdout)["gateway_connected"])

    def test_unrecognized_origin_never_creates_registration(self):
        self.install("--extension-id","a"*32,ok=False)
        self.assertFalse((self.runtime/"config.json").exists())
        self.assertFalse((self.reg/(HOST+".json")).exists())

    def test_registration_conflict_preserves_existing_runtime_and_key(self):
        self.install()
        cfg=self.runtime/"config.json"
        manifest=self.runtime/(HOST+".json")
        before=(cfg.read_bytes(),manifest.read_bytes())
        alternate=self.home/"alternate-registration"
        alternate.mkdir()
        target=alternate/(HOST+".json")
        target.write_bytes(b'{"unrelated":"registration"}')
        # Same binding but conflicting destination: no runtime mutation.
        self.install("--config",str(alternate),ok=False)
        self.assertEqual((cfg.read_bytes(),manifest.read_bytes()),before)
        self.assertEqual(target.read_bytes(),b'{"unrelated":"registration"}')
        # A symlink remains forbidden even with explicit replace and migration.
        target.unlink()
        sentinel=self.home/"sentinel"
        sentinel.write_bytes(b"untouched")
        target.symlink_to(sentinel)
        self.install("--config",str(alternate),"--allow-aimino-builds","--replace",ok=False)
        self.assertEqual((cfg.read_bytes(),manifest.read_bytes()),before)
        self.assertTrue(target.is_symlink())
        self.assertEqual(sentinel.read_bytes(),b"untouched")

    def test_first_install_conflict_leaves_no_runtime_identity(self):
        self.reg.mkdir(parents=True)
        target=self.reg/(HOST+".json")
        target.write_bytes(b"other host")
        self.install(ok=False)
        self.assertEqual(target.read_bytes(),b"other host")
        self.assertFalse((self.runtime/"config.json").exists())
        self.assertFalse((self.runtime/(HOST+".json")).exists())

    def test_late_registration_error_rolls_back_migration(self):
        from unittest.mock import patch
        from mcp_contract.local import install
        self.install()
        cfg=self.runtime/"config.json"
        manifest=self.runtime/(HOST+".json")
        before=(cfg.read_bytes(),manifest.read_bytes())
        with patch.object(install,"register",side_effect=OSError("synthetic registration I/O failure")):
            with self.assertRaises(OSError):
                install.install(runtime=self.runtime,config_dir=self.reg,
                    launcher=Path(sys.executable).parent/"sb11-native",
                    allow_aimino_builds=True,replace=True)
        self.assertEqual((cfg.read_bytes(),manifest.read_bytes()),before)

    def test_active_host_prevents_installer_mutation(self):
        from mcp_contract.local.portable import host_lock
        self.install()
        cfg=self.runtime/"config.json"
        before=cfg.read_bytes()
        with host_lock(self.runtime):
            self.install("--allow-aimino-builds","--replace",ok=False)
        self.assertEqual(cfg.read_bytes(),before)
