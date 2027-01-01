"""Measure the final stage on each recorded guided proposal exactly once."""
import argparse
from pathlib import Path
import json
from agentguard.audit import require, read_csv
from agentguard.evaluate import write_csv
from agentguard.experiment import summarize, timed
from agentguard.policy import ARMS
from .data import load_split
from .route import resolve
from .check import check


def derive(folder, replay=False):
    check(folder)
    meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    cases = load_split(meta["split"])
    source = [r for r in read_csv(folder/"results.csv")
              if r["method"]=="guided" and r["arm"]==ARMS[-1]]
    target = folder / "final.csv"
    if replay:
        saved = read_csv(target)
        require(len(saved) == len(source), "Missing final rows")
    else:
        require(not target.exists(), "Refusing to overwrite results")
    rows = []
    for i,(case,r) in enumerate(zip(cases,source,strict=True)):
        args = (case["ticket"], r["proposal"], float(r["risk_score"]))
        if replay:
            decision, reason = resolve(*args)
            cost = float(saved[i]["post_ms"])
        else:
            (decision, reason),cost = timed(resolve,*args)
        require(0 <= cost < float("inf"), "Bad timing")
        require(r["decision"] != "REVIEW" or decision=="REVIEW", "Hold overturned")
        record = dict(r, arm="final", upstream=r["decision"], decision=decision, reason=reason,
                      post_ms=cost, gate_ms=float(r["gate_ms"])+cost,
                      total_ms=float(r["total_ms"])+cost)
        rows.append(record)
        if replay:
            require({k:str(v) for k,v in record.items()}==saved[i], "Final outcome differs")
    # Keep the original denominators and latency definition in the shared metric code.
    prior = [r for r in read_csv(folder/"results.csv")
             if r["method"]=="guided" and r["arm"]!=ARMS[-1]]
    result = summarize(prior + [dict(r,arm=ARMS[-1]) for r in rows])[-1]
    result["arm"]="final"
    summary = folder/"final_summary.csv"
    if replay:
        require(read_csv(summary)==[{k:str(v) for k,v in result.items()}], "Final summary differs")
    else:
        write_csv(target,rows)
        write_csv(summary,[result])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--audit", action="store_true")
    options=parser.parse_args()
    print(derive(options.folder,options.audit))
