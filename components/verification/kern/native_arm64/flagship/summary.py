import json
from pathlib import Path
import sys

out=Path(sys.argv[1])
stages={}
for phase in ("source","source-retry","extension","extension-retry","recipient","recipient-retry","disable","compose",
              "audit","grant-one","grant-two","activate-before","mutate","activate-after","prime-race","race","replay","unavailable"):
    log=out/(phase+"-runtime.json")
    if not log.exists():
        continue
    data=json.loads((out/(phase+".json")).read_text()) if (out/(phase+".json")).is_file() else {}
    runtime=json.loads(log.read_text())
    executable=json.loads((out/(phase+"-exec.json")).read_text())["counts"]
    attempts=sum(row.get("attempts",0) for row in runtime["outcomes"])
    stages[phase]={"passed":data.get("passed",False),"error":data.get("error"),"model_requests":attempts,
                   "model_processes":executable.get("llama-server",0),"evaluators":executable.get("_kern_worker.py",0),
                   "model_processes_reaped":all(r.get("child_reaped") for r in runtime["outcomes"]),
                   "sqlite_integrity":data.get("database_after",{}).get("sqlite_integrity"),
                   "default_corrections":len(data.get("corrections",[]))}
acquired=all(any(stages.get(name+s,{}).get("passed") for s in ("","-retry")) for name in ("source","extension","recipient"))
replay=all(stages.get(name,{}).get("passed") for name in ("disable","compose","replay","unavailable"))
maintenance=all(stages.get(name,{}).get("passed") for name in ("audit","grant-one","grant-two","activate-before","mutate","activate-after"))
deterministic=[x for name,x in stages.items() if not name.startswith(("source","extension","recipient"))]
zero=all(x["model_requests"]==x["model_processes"]==0 for x in deterministic)
summary={"scope":"EC2 read-only userspace, native ARM64 runner kernel, fresh processes on one boot",
         "A_to_E_with_fresh_process_reopen":bool(acquired and replay and zero),"full_guest_reboot":False,
         "two_managed_subscribers_and_mutation":maintenance,"zero_model_calls_in_deterministic_phases":zero,
         "inflight_revocation_and_supersession":stages.get("race", {}).get("passed", False),
         "stages":stages,"attempts_total":sum(v["model_requests"] for v in stages.values()),
         "model_processes_total":sum(v["model_processes"] for v in stages.values()),
         "evaluators_total":sum(v["evaluators"] for v in stages.values())}
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary))
if not (acquired and replay and maintenance and zero and stages.get("race", {}).get("passed")):
    sys.exit(1)
