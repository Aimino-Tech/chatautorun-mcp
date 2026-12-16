"""Clean-venv installer, native-host handshake, and MCP stdio startup smoke test."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import tempfile
import time
import venv

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_contract.local.identity import AIMINO_BUILD_IDS, origin_for

ROOT = Path(__file__).resolve().parents[1]
HOST = "de.aimino.sb11_queue"
ORIGIN = "chrome-extension://dddpdehleflcpcdmecdoamdmkmgbkmhc/"


def run(args, env, timeout=180):
    result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {args}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}")
    return result


def read_exact(stream, size, timeout=10):
    deadline = time.monotonic() + timeout
    data = bytearray()
    while len(data) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([stream], [], [], remaining)[0]:
            raise TimeoutError("native-host handshake timed out")
        chunk = stream.read(size - len(data))
        if not chunk:
            raise EOFError("native host closed stdout during handshake")
        data.extend(chunk)
    return bytes(data)


async def verify_mcp_server(server, runtime, env):
    params = StdioServerParameters(
        command=str(server),
        args=["--runtime", str(runtime), "--actor", "local-owner"],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            tools = await client.list_tools()
            names = {tool.name for tool in tools.tools}
            assert {"get_status", "submit_prompt", "get_result"} <= names, sorted(names)
    print("CLEAN_INSTALL_MCP_SERVER_START_PASS", flush=True)


def main():
    if sys.platform != "linux":
        print("CLEAN_INSTALL_START_SMOKE_SKIPPED_NON_LINUX", flush=True)
        return 0

    with tempfile.TemporaryDirectory(prefix="sb11-clean-install-") as tmp:
        root = Path(tmp)
        home = root / "home"
        home.mkdir()
        venv_dir = root / ".venv"
        venv.EnvBuilder(with_pip=True).create(venv_dir)
        scripts = venv_dir / "bin"
        python = scripts / "python"
        env = dict(os.environ)
        env.update({
            "HOME": str(home),
            "USERPROFILE": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "PYTHONNOUSERSITE": "1",
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
            "PATH": str(scripts) + os.pathsep + env.get("PATH", ""),
        })

        run([str(python), "-m", "pip", "install", "--disable-pip-version-check", str(ROOT)], env, timeout=240)
        install_cli = scripts / "chatautorun-install"
        native = scripts / "sb11-native"
        server = scripts / "chatautorun-mcp"
        aliases = [install_cli, scripts / "sb11-install", native, server, scripts / "sb11-mcp", scripts / "sb11-check"]
        for executable in aliases:
            assert executable.is_file(), f"missing installed entry point: {executable}"
        for executable in aliases:
            run([str(executable), "--help"], env, timeout=30)

        runtime = home / ".local/share/sb11-mcp-portable"
        native_config = home / ".config/google-chrome/NativeMessagingHosts"
        installed = run([str(install_cli), "--config", str(native_config)], env, timeout=30)
        client_config = json.loads(installed.stdout)
        client = client_config["mcpServers"]["chatautorun"]
        assert Path(client["command"]).resolve() == server.resolve(), client
        assert client["args"] == ["--runtime", str(runtime), "--actor", "local-owner"]
        manifest = json.loads((runtime / (HOST + ".json")).read_text(encoding="utf-8"))
        assert Path(manifest["path"]).resolve() == native.resolve(), manifest
        assert manifest["allowed_origins"] == [ORIGIN], manifest
        assert (native_config / (HOST + ".json")).is_file()

        # The opt-in multi-build path remains an exact four-origin allowlist,
        # never a wildcard or an implicit expansion of the default install.
        home_multi = root / "home-multi"
        home_multi.mkdir()
        multi_env = dict(env)
        multi_env.update({"HOME": str(home_multi), "USERPROFILE": str(home_multi),
                          "XDG_CONFIG_HOME": str(home_multi / ".config")})
        multi_runtime = home_multi / ".local/share/sb11-mcp-portable"
        multi_config = home_multi / ".config/google-chrome/NativeMessagingHosts"
        multi_install = run([str(install_cli), "--config", str(multi_config), "--allow-aimino-builds"], multi_env, timeout=30)
        multi_client = json.loads(multi_install.stdout)["mcpServers"]["chatautorun"]
        multi_manifest = json.loads((multi_runtime / (HOST + ".json")).read_text(encoding="utf-8"))
        expected_origins = [origin_for(extension_id) for extension_id in AIMINO_BUILD_IDS]
        assert len(AIMINO_BUILD_IDS) == 4, AIMINO_BUILD_IDS
        assert multi_manifest["allowed_origins"] == expected_origins, multi_manifest
        assert ORIGIN in expected_origins and "*" not in multi_manifest["allowed_origins"]
        assert Path(multi_client["command"]).resolve() == server.resolve()
        print("CLEAN_INSTALL_MULTI_ORIGIN_ALLOWLIST_PASS", flush=True)

        host = subprocess.Popen(
            [str(native), "--runtime", str(runtime), ORIGIN],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=env, bufsize=0,
        )
        try:
            frame_size = struct.unpack("=I", read_exact(host.stdout, 4))[0]
            hello = json.loads(read_exact(host.stdout, frame_size))
            assert hello == {"type": "hello", "actor": "local-owner", "features": ["user_shared_response"]}, hello
            ready = json.dumps({"type": "ready"}, separators=(",", ":")).encode()
            host.stdin.write(struct.pack("=I", len(ready)) + ready)
            host.stdin.flush()
            endpoint = runtime / "endpoint.json"
            deadline = time.monotonic() + 8
            while not endpoint.is_file() and time.monotonic() < deadline and host.poll() is None:
                time.sleep(0.05)
            assert endpoint.is_file() and host.poll() is None, "native host did not publish its authenticated endpoint"
            print("CLEAN_INSTALL_NATIVE_HOST_START_PASS", flush=True)
            asyncio.run(verify_mcp_server(server, runtime, env))
        finally:
            if host.poll() is None:
                try:
                    host.stdin.close()
                except OSError:
                    pass
                try:
                    host.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    host.terminate()
                    host.wait(timeout=5)
        print("CLEAN_INSTALL_LAUNCHER_ALL_PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
