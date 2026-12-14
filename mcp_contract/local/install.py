"""Install Chrome native host for current user; print local MCP client configuration."""
import argparse,json,re,secrets,sys,stat
from pathlib import Path
from .portable import default_runtime,init_runtime,config,write_private,host_lock,read_private
from mcp_contract.adapter import ident
from .identity import resolve_extension_id, origin_for, configured_origins, AIMINO_BUILD_IDS

HOST="de.aimino.sb11_queue"
REG=chr(92).join(("Software","Google","Chrome","NativeMessagingHosts",HOST))

def registration_preflight(manifest,config_dir,replace,data=None):
    """Check all known registration conflicts before changing the runtime."""
    if sys.platform=="win32":
        import winreg as w
        for view in (w.KEY_WOW64_32KEY,w.KEY_WOW64_64KEY):
            try:
                with w.OpenKey(w.HKEY_CURRENT_USER,REG,0,w.KEY_READ|view) as key:
                    old=w.QueryValueEx(key,None)[0]
                if old!=str(manifest) and not replace:raise FileExistsError("existing Chrome native host; use --replace after disconnect")
            except FileNotFoundError:pass
    else:
        target=config_dir/(HOST+".json")
        if target.is_symlink():raise PermissionError("native manifest symlink not allowed")
        if target.exists():
            if not stat.S_ISREG(target.lstat().st_mode):raise PermissionError("native manifest must be a regular file")
            if target.read_bytes()!=(manifest.read_bytes() if data is None else data) and not replace:
                raise FileExistsError("existing Chrome native host; use --replace after disconnect")
        elif config_dir.exists() and not config_dir.is_dir():
            raise NotADirectoryError(str(config_dir))

def register(manifest,config_dir,replace=False):
    data=manifest.read_bytes()
    registration_preflight(manifest,config_dir,replace,data)
    if sys.platform=="win32":
        import winreg as w
        for view in (w.KEY_WOW64_32KEY,w.KEY_WOW64_64KEY):
            with w.CreateKeyEx(w.HKEY_CURRENT_USER,REG,0,w.KEY_WRITE|view) as key:
                w.SetValueEx(key,None,0,w.REG_SZ,str(manifest))
    else:
        config_dir.mkdir(parents=True,exist_ok=True)
        target=config_dir/(HOST+".json")
        # Replace the registration atomically rather than truncating in place.
        write_private(target,data)

def client_config(command, client="generic"):
    """Build client configuration without changing the client's own files."""
    if client == "opencode":
        return {"mcp":{"sb11":{"type":"local","command":command}}}
    if client == "legacy":
        return {"mcp":{"servers":{"sb11":{"type":"local","command":command}}}}
    if client == "vscode":
        return {"servers":{"chatautorun":{"type":"stdio","command":command[0],"args":command[1:]}}}
    if client == "generic":
        return {"mcpServers":{"chatautorun":{"command":command[0],"args":command[1:]}}}
    raise ValueError("unknown MCP client configuration")

def install(extension_id=None,runtime=None,config_dir=None,actor="local-owner",replace=False,launcher=None,opencode_v1=False,allow_custom_extension_id=False,allow_aimino_builds=False,client="generic"):
    if allow_aimino_builds and extension_id is not None and extension_id not in AIMINO_BUILD_IDS:
        raise ValueError("unrecognized Aimino build ID")
    extension_id=resolve_extension_id(extension_id,allow_custom_extension_id or allow_aimino_builds)
    runtime=runtime or default_runtime()
    if not ident(actor):raise ValueError("invalid actor")
    client_config(["validation"], "opencode" if opencode_v1 else client)
    init_runtime(runtime)
    origin=origin_for(extension_id)
    origins=[origin_for(i) for i in AIMINO_BUILD_IDS] if allow_aimino_builds else [origin]
    # Chrome runs the installed console executable directly. Custom Linux
    # QA runtime uses a disposable launcher; Windows uses default runtime.
    if launcher is None:
        if runtime!=default_runtime():raise ValueError("custom runtime requires explicit test launcher")
        launcher=Path(sys.executable).parent/("sb11-native.exe" if sys.platform=="win32" else "sb11-native")
    if not launcher.is_file():raise FileNotFoundError("Install package with pip first")
    with host_lock(runtime):
        cf=runtime/"config.json"
        if cf.exists() or cf.is_symlink():
            old,_=config(runtime)
            if (old["origin"],old["actor"],set(configured_origins(old)))!=(origin,actor,set(origins)):
                if not replace:raise FileExistsError("existing binding; disconnect and use --replace")
                old={"origin":origin,"actor":actor,"key":secrets.token_hex(32)}
        else:old={"origin":origin,"actor":actor,"key":secrets.token_hex(32)}
        if allow_aimino_builds:old["allowed_origins"]=origins
        else:old.pop("allowed_origins",None)
        manifest=runtime/(HOST+".json")
        data=json.dumps({"name":HOST,"description":"SB11 local queue bridge",
            "path":str(launcher),"type":"stdio","allowed_origins":origins},indent=2).encode()
        reg_dir=config_dir or Path.home()/".config/google-chrome/NativeMessagingHosts"
        registration_preflight(manifest,reg_dir,replace,data)
        previous={p:read_private(p) if p.exists() or p.is_symlink() else None for p in (manifest,cf)}
        changed=[]
        try:
            for path,body in ((manifest,data),(cf,json.dumps(old).encode())):
                if body!=previous[path]:
                    write_private(path,body)
                    changed.append(path)
            register(manifest,reg_dir,replace)
        except Exception:
            # Failed registration must not silently rotate the key or leave
            # a different runtime identity behind. Restore only our changes.
            for path in reversed(changed):
                if previous[path] is None:path.unlink(missing_ok=True)
                else:write_private(path,previous[path])
            raise
    command=[str(Path(sys.executable).parent/("chatautorun-mcp.exe" if sys.platform=="win32" else "chatautorun-mcp")),"--runtime",str(runtime),"--actor",actor]
    print(json.dumps(client_config(command, "opencode" if opencode_v1 else client),indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extension-id",help="Defaults to the stable ID pinned in the SB11 MCP dev.9 extension manifest.")
    p.add_argument("--allow-custom-extension-id",action="store_true",help="Allow an intentionally different extension ID for a custom build.")
    p.add_argument("--allow-aimino-builds",action="store_true",help="Explicitly allow the three known Aimino build IDs; one active owner-approved session only.")
    p.add_argument("--actor",default="local-owner")
    p.add_argument("--replace",action="store_true")
    p.add_argument("--client",choices=("generic","vscode","opencode","legacy"),default="generic",help="configuration format (default: standard mcpServers JSON)")
    p.add_argument("--opencode-v1",action="store_true",help="backward-compatible alias for --client opencode")
    p.add_argument("--config",type=Path,help="Linux Chrome NativeMessagingHosts directory")
    a=p.parse_args()
    install(a.extension_id,default_runtime(),a.config,a.actor,a.replace,opencode_v1=a.opencode_v1,allow_custom_extension_id=a.allow_custom_extension_id,allow_aimino_builds=a.allow_aimino_builds,client=a.client)
if __name__=="__main__":main()
