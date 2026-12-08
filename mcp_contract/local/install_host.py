"""Explicit Linux user-scope host registration. No browser/session access."""
import argparse,json,os,re,shlex,sys
from pathlib import Path
from mcp_contract.adapter import ident

def install(extension_id,actor,config,runtime):
    if not re.fullmatch(r"[a-p]{32}",extension_id) or not ident(actor):raise ValueError("invalid identity")
    if not config.is_absolute() or not runtime.is_absolute():raise ValueError("absolute paths required")
    config.mkdir(parents=True,exist_ok=True);runtime.mkdir(parents=True,exist_ok=True,mode=0o700)
    if runtime.is_symlink() or runtime.stat().st_uid!=os.getuid() or runtime.stat().st_mode&0o777!=0o700:
        raise ValueError("private runtime required")
    origin="chrome-extension://"+extension_id+"/"
    exe=runtime/"native-host.sh"
    manifest=config/"de.aimino.sb11_queue.json"
    if exe.exists() or manifest.exists():raise FileExistsError("registration exists; review first")
    cmd=[sys.executable,str(Path(__file__).with_name("host.py").resolve()),"--socket",str(runtime/"queue.sock"),"--actor",actor,"--origin",origin]
    with exe.open("x") as f:f.write("#!/bin/sh\nexec "+shlex.join(cmd)+' "$@"\n')
    exe.chmod(0o700)
    with manifest.open("x") as f:
        json.dump({"name":"de.aimino.sb11_queue","description":"SB11 private local queue relay",
            "path":str(exe),"type":"stdio","allowed_origins":[origin]},f,indent=2)
    print("Registered exact extension ID; socket:",runtime/"queue.sock")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--extension-id",required=True);p.add_argument("--actor",required=True)
    p.add_argument("--config",type=Path,required=True);p.add_argument("--runtime",type=Path,required=True)
    a=p.parse_args();install(a.extension_id,a.actor,a.config,a.runtime)
