"""Regression coverage for console-script discovery and native-host installation."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from mcp_contract.local import install as installer
from mcp_contract.local.identity import EXTENSION_ID


class InstallerLauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="mcp-installer-launcher-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def executable(self,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text("#!/bin/sh\nexit 0\n",encoding="utf-8")
        path.chmod(0o700)
        return path

    def test_active_installer_directory_wins_over_python_executable_directory(self):
        scripts=self.root/"user-bin"
        python_bin=self.root/"python-bin"
        installer_path=self.executable(scripts/"sb11-install")
        native=self.executable(scripts/"sb11-native")
        server=self.executable(scripts/"chatautorun-mcp")
        self.executable(python_bin/"sb11-native")
        self.executable(python_bin/"chatautorun-mcp")
        with patch.object(installer.sys,"argv",[str(installer_path)]), \
             patch.object(installer.sys,"executable",str(python_bin/"python")), \
             patch.object(installer.sysconfig,"get_path",return_value=str(python_bin)), \
             patch.object(installer.shutil,"which",return_value=None):
            self.assertEqual(installer.resolve_console_script("sb11-native"),native.resolve())
            self.assertEqual(installer.resolve_console_script("chatautorun-mcp"),server.resolve())

    def test_pip_user_scripts_scheme_is_used_when_module_is_invoked(self):
        source_file=self.root/"checkout/mcp_contract/local/install.py"
        default_bin=self.root/"prefix/bin"
        user_bin=self.root/"user/bin"
        native=self.executable(user_bin/"sb11-native")
        server=self.executable(user_bin/"chatautorun-mcp")
        with patch.object(installer.sys,"argv",[str(source_file)]), \
             patch.object(installer.sys,"executable",str(default_bin/"python")), \
             patch.object(installer.sysconfig,"get_default_scheme",return_value="posix_prefix"), \
             patch.object(installer.sysconfig,"get_preferred_scheme",return_value="posix_user"), \
             patch.object(installer.sysconfig,"get_path",side_effect=lambda name,scheme=None:
                           str(default_bin if scheme=="posix_prefix" else user_bin)), \
             patch.object(installer.shutil,"which",return_value=None):
            self.assertEqual(installer.resolve_console_script("sb11-native"),native.resolve())
            self.assertEqual(installer.resolve_console_script("chatautorun-mcp"),server.resolve())

    def test_windows_uses_exe_console_launchers(self):
        scripts=self.root/"Scripts"
        installer_path=self.executable(scripts/"sb11-install.exe")
        native=self.executable(scripts/"sb11-native.exe")
        server=self.executable(scripts/"chatautorun-mcp.exe")
        with patch.object(installer.sys,"platform","win32"), \
             patch.object(installer.sys,"argv",[str(installer_path)]), \
             patch.object(installer.shutil,"which",return_value=None):
            self.assertEqual(installer.resolve_console_script("sb11-native"),native.resolve())
            self.assertEqual(installer.resolve_console_script("chatautorun-mcp"),server.resolve())

    def test_missing_entrypoint_fails_with_reinstall_guidance(self):
        module=self.root/"checkout/mcp_contract/local/install.py"
        with patch.object(installer.sys,"argv",[str(module)]), \
             patch.object(installer.sys,"executable",str(self.root/"python/bin/python")), \
             patch.object(installer.sysconfig,"get_path",return_value=str(self.root/"empty")), \
             patch.object(installer.shutil,"which",return_value=None):
            with self.assertRaisesRegex(FileNotFoundError,"pip install --upgrade chatautorun-mcp"):
                installer.resolve_console_script("sb11-native")

    @unittest.skipUnless(sys.platform=="linux","Linux isolated native registration")
    def test_install_writes_resolved_host_and_server_commands(self):
        scripts=self.root/"isolated-scripts"
        installer_path=self.executable(scripts/"sb11-install")
        native=self.executable(scripts/"sb11-native")
        server=self.executable(scripts/"chatautorun-mcp")
        runtime=self.root/"runtime"
        config=self.root/"chrome/NativeMessagingHosts"
        with patch.object(installer,"default_runtime",return_value=runtime), \
             patch.object(installer.sys,"argv",[str(installer_path)]), \
             patch.object(installer.sysconfig,"get_path",return_value=str(self.root/"python/bin")), \
             patch.object(installer.shutil,"which",return_value=None):
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                installer.install(extension_id=EXTENSION_ID,runtime=runtime,config_dir=config)
        host=json.loads((runtime/(installer.HOST+".json")).read_text(encoding="utf-8"))
        client=json.loads(output.getvalue())
        self.assertEqual(Path(host["path"]),native.resolve())
        self.assertEqual(Path(client["mcpServers"]["chatautorun"]["command"]),server.resolve())
        self.assertEqual(client["mcpServers"]["chatautorun"]["args"],
                         ["--runtime",str(runtime),"--actor","local-owner"])
        self.assertTrue((runtime/"config.json").is_file())
        self.assertTrue((config/(installer.HOST+".json")).is_file())


if __name__=="__main__":
    unittest.main()
