"""Verify clean, exact-candidate Digital Twin receipts for the requested run count."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from .digital_twin import (verify_probe_output, verify_recovery_output,
                           verify_capacity_output, verify_streaming_output,
                           verify_capture_output, verify_persistent_composer_output)
from .local.suite import TOOLS_LOCAL
from .local.snapshot import NAMES


def require(condition, message):
    if not condition:
        raise ValueError(message)


def qualify(root, mcp, sb11, repetitions=3):
    require(all(re.fullmatch(r"[a-f0-9]{40}", x) for x in (mcp, sb11)), "Exact commit IDs required")
    require(type(repetitions) is int and repetitions in (1, 3), "Repetitions must be 1 or 3")
    dirs = sorted(root.glob("mcp-twin-*"))
    expected_dirs = [f"mcp-twin-{n}" for n in range(1, repetitions + 1)]
    require([d.name for d in dirs] == expected_dirs,
            f"Exactly {repetitions} named qualification receipt(s) required")
    seen=set()
    common=None
    summary=[]
    empty_digest=hashlib.sha256(b"").hexdigest()
    for d in dirs:
        def read(name):
            return (d/name).read_text(encoding="utf-8")
        r=json.loads(read("result.json"))
        require(r.get("status")=="PASS" and r.get("development_only") is False and r.get("cli_long_wait")=="PASS", f"{d.name}: unqualified run")
        require(r.get("mcp_revision")==mcp and r.get("sb11_revision")==sb11, f"{d.name}: wrong commit")
        for key,revision in (("mcp",mcp),("sb11",sb11)):
            require(r.get("sources",{}).get(key)=={"revision":revision,"dirty":False,"changes_sha256":empty_digest}, f"{d.name}: dirty source")
        run_id=r.get("run_id")
        require(isinstance(run_id,str) and re.fullmatch(r"[a-f0-9]{32}",run_id) and run_id not in seen, f"{d.name}: missing or duplicate run ID")
        seen.add(run_id)
        require(r.get("requested_runs")==1 and isinstance(r.get("runs"),list) and len(r["runs"])==1, f"{d.name}: wrong repetition count")
        run=r["runs"][0]
        require(run.get("status")=="PASS" and run.get("run")==1, f"{d.name}: failed repetition")
        require(r.get("expected_tools")==sorted(TOOLS_LOCAL) and r.get("expected_export_tools")==sorted(NAMES), f"{d.name}: wrong tool catalog")
        version=r.get("sb11_version","")
        digest=r.get("package_sha256","")
        require(isinstance(version,str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}",version) and isinstance(digest,str) and re.fullmatch(r"[a-f0-9]{64}",digest), f"{d.name}: invalid build identity")
        versions=tuple(r.get(k) for k in ("mcp_version","mcp_sdk","playwright","sb11_version","package_sha256"))
        require(all(isinstance(x,str) and x for x in versions), f"{d.name}: missing dependency identity")
        require(common is None or common==versions, f"{d.name}: different build or dependencies")
        common=versions
        require(read("build.log").splitlines().count("SHA256 "+digest)==1, f"{d.name}: build digest not confirmed")
        contract=read("contracts.log")
        counts=re.findall(r"^Ran ([1-9][0-9]*) tests? in [0-9.]+s$",contract,re.M)
        require(len(counts)==1 and len(re.findall(r"^OK(?: \(skipped=[0-9]+\))?$",contract,re.M))==1 and not re.search(r"^FAILED",contract,re.M),f"{d.name}: contracts not confirmed")
        require(read("cli-long-wait.log").splitlines().count("MCP_CLI_LONG_WAIT_ALL_PASS")==1, f"{d.name}: CLI long wait missing")
        checks=verify_probe_output(read("native-1.log"),version)
        checks.update(recovery_checks=verify_recovery_output(read("recovery-1.log"),version),
                      capacity_checks=verify_capacity_output(read("capacity-1.log"),version),
                      streaming_checks=verify_streaming_output(read("streaming-1.log"),version),
                      capture_checks=verify_capture_output(read("capture-1.log")),
                      persistent_checks=verify_persistent_composer_output(read("persistent-1.log")))
        require(all(run.get(k)==v for k,v in checks.items()), f"{d.name}: log/receipt mismatch")
        require(all(type(checks[k]) is int and checks[k]>0 for k in ("checks","recovery_checks","capacity_checks","streaming_checks","capture_checks","persistent_checks")),f"{d.name}: empty checks")
        summary.append({"repetition":d.name,"run_id":run_id,"contract_tests":int(counts[0]),**checks})
    totals = {
        "contract_test_executions": sum(x["contract_tests"] for x in summary),
        "native_checks": sum(x["checks"] for x in summary),
        "recovery_checks": sum(x["recovery_checks"] for x in summary),
        "capacity_checks": sum(x["capacity_checks"] for x in summary),
        "streaming_checks": sum(x["streaming_checks"] for x in summary),
        "capture_checks": sum(x["capture_checks"] for x in summary),
        "persistent_checks": sum(x["persistent_checks"] for x in summary),
    }
    totals["all_e2e_checks"] = sum(v for k,v in totals.items() if k.endswith("_checks"))
    return {"schema_version":2,"status":"PASS","mcp_revision":mcp,"sb11_revision":sb11,
            "requested_repetitions":repetitions,
            "package_sha256":common[-1],"sb11_version":common[-2],"totals":totals,"runs":summary}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--mcp-ref",required=True)
    p.add_argument("--sb11-ref",required=True)
    p.add_argument("--repetitions",type=int,choices=(1,3),default=3)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=qualify(a.root,a.mcp_ref,a.sb11_ref,a.repetitions)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print("MCP_QUALIFICATION_ALL_PASS",result["sb11_version"],result["requested_repetitions"],flush=True)


if __name__=="__main__":
    main()
