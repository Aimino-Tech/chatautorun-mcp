"""Read-only local registration diagnostics; never print installation key."""
import json,sys
from pathlib import Path
from .portable import config,read_private,exchange
from .install import REG,HOST
from .identity import EXTENSION_ID, configured_origins

def diagnose(runtime,actor):
    out={"platform":sys.platform,"runtime":str(runtime),"config":"missing","registry":{},"native_executable":False,"endpoint_present":False,"transport":"not-tested","expected_extension_id":EXTENSION_ID}
    try:
        c,_=config(runtime)
        out["config"]="ok";out["extension_origin"]=c["origin"];out["actor_matches"]=c["actor"]==actor
        out["registered_extension_id"]=c["origin"].removeprefix("chrome-extension://").removesuffix("/")
        origins=configured_origins(c)
        out["allowed_extension_ids"]=[o.removeprefix("chrome-extension://").removesuffix("/") for o in origins]
        out["extension_id_matches"]=EXTENSION_ID in out["allowed_extension_ids"]
    except Exception as e:
        out["config"]=type(e).__name__;return out
    manifest=runtime/(HOST+".json")
    try:
        m=json.loads(read_private(manifest))
        out["native_executable"]=Path(m["path"]).is_file()
        out["manifest_origin_matches"]=isinstance(m["allowed_origins"],list) and len(m["allowed_origins"])==len(origins) and set(m["allowed_origins"])==set(origins)
    except Exception as e:out["manifest_error"]=type(e).__name__
    if sys.platform=="win32":
        import winreg as w
        for name,view in (("32-bit",w.KEY_WOW64_32KEY),("64-bit",w.KEY_WOW64_64KEY)):
            try:
                with w.OpenKey(w.HKEY_CURRENT_USER,REG,0,w.KEY_READ|view) as k:
                    out["registry"][name]=w.QueryValueEx(k,None)[0]==str(manifest)
            except OSError:out["registry"][name]=False
    out["endpoint_present"]=(runtime/"endpoint.json").exists()
    try:
        result=exchange(runtime,actor,{"op":"status"})
        out["transport"]="connected" if result.get("ok") else "queue-unavailable"
        if not result.get("ok"):out["queue_error"]=result.get("error","unknown")
    except Exception as e:out["transport"]=type(e).__name__
    return out
