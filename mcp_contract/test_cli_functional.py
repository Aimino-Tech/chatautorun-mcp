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
