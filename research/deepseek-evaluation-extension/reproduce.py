"""Reproduce the public DeepSeek cohort summary from sanitized metrics."""
import json
from pathlib import Path
from decimal import Decimal
from statistics import mean
from collections import Counter

HERE = Path(__file__).resolve().parent


def aggregate(rows):
    valid=[r for r in rows if r["schema_valid"]]
    p=[r["precision"] for r in valid if r["precision"] is not None]
    q=[r["recall"] for r in valid if r["recall"] is not None]
    scorable=[r for r in valid if r["state_matched"] is not None]
    return {"attempts":len(rows),"schema_valid":len(valid),
            "mechanical_pass":sum(r["mechanical_valid"] for r in valid),
            "precision_mean":mean(p) if p else None,"precision_n":len(p),
            "recall_mean":mean(q) if q else None,"recall_n":len(q),
            "state_scorable":len(scorable),"state_unscorable_schema_valid":len(valid)-len(scorable),
            "state_full":sum(r["state_edges"]==[r["state_matched"]]*2 for r in scorable)}


def main():
    data=json.loads((HERE/"results.json").read_bytes())
    rows=data["rows"]
    assert len(rows)==30 and len({r["slot"] for r in rows})==30
    assert set(Counter(r["checkpoint"] for r in rows).values())=={5}
    assert len({(r["checkpoint"],r["replicate"]) for r in rows})==30
    assert aggregate(rows)==data["comparison"]["deepseek"]
    for cut,expected in data["by_checkpoint"].items():
        assert aggregate([r for r in rows if r["checkpoint"]==cut])==expected
    original=json.loads((HERE.parent/"world-model-evaluation/evidence.json").read_bytes())
    for model in ("mini","sonnet","opus"):
        old=[]
        for x in original["development"]:
            if x["model"]!=model:continue
            a,b,c=x["projected_counts"]
            old.append({"schema_valid":x["schema_valid"],"mechanical_valid":not x["mechanical_flags"],
                        "precision":a/(a+b) if a+b else None,"recall":a/(a+c) if a+c else None,
                        "state_matched":x["state_matched"],"state_edges":x["state_edges"]})
        assert aggregate(old)==data["comparison"][model]
    assert str(sum(Decimal(r["actual_cost_usd"]) for r in rows))==data["total_usd"]
    assert Counter(r["finish_reason"] for r in rows)==data["finish_reasons"]
    assert len(data["D03_impossible_fail_witnesses"])==4
    assert all(w["explicit_impossible"]==[3,4] and w["legal_support"]==[0,1,2]
               for w in data["D03_impossible_fail_witnesses"])
    print("Verified four-model summaries, per-cut counts, finish reasons, cost and four recorded D03 witnesses.")
    print(json.dumps(data["comparison"],indent=2))


if __name__=="__main__":
    main()
