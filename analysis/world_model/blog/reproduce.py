"""Offline calculations from the bounded public fixture and outcome excerpts."""
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction as F
import json
from math import sqrt
from pathlib import Path
import re

from decision_pilot import choose, observation_differences, planning_comparison, structural_comparison
from percival_oracle import Oracle

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_bytes())


def panels():
    data = load("percival-graphs.json")
    return data["reference"], data["opus"]


def vote_pair(approved, modified, retry, pivotal=F(1, 2)):
    base, alt = ({"Approve": value, "Reject": pivotal * retry + (1-pivotal) * value}
                 for value in (approved, modified))
    a, b = choose(base), choose(alt)
    return base, alt, a, b, base[a] - base[b]


def quest5():
    cases = load("quest5-histograms.json")
    primary, sensitivity = {}, {}
    for code, views in cases.items():
        by_view = list(views.values())
        def success(hist, p):
            return sum(n * (1-p)**int(k) for k, n in hist.items()) / sum(hist.values())
        def values(p, pivot):
            return vote_pair(*(success(hist,p) for hist in by_view), F(3,20), pivot)
        base, alt, a, b, regret = values(F(1,2), F(1,2))
        primary[code] = {
            **{k: {"world_count": sum(h.values()), "margin": str(v["Approve"] - v["Reject"]),
                   "values": {action:str(value) for action,value in v.items()}, "vote": vote}
               for k,h,v,vote in zip(views,by_view,(base,alt),(a,b))},
            "reference_regret": str(regret)}
        sensitivity[code] = [{ "same_vote": a == b, "regret": str(regret)}
            for _,_,a,b,regret in (values(p,k) for p,k in ((F(1,2),1),(F(1,2),0),(F(1,4),F(1,2)),(F(3,4),F(1,2))))]
    return {"primary": primary, "sensitivity": sensitivity}


def wilson(k,n):
    z = 1.959963984540054
    p = k/n
    center = (p+z*z/(2*n))/(1+z*z/n)
    half = z*sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0,center-half),min(1,center+half)]


def repeat_summary(reference):
    rows = []
    for run in load("opus-repeats.json"):
        score = structural_comparison(run["graph"], reference)
        guard = run["failure_guard"]
        explicit = bool(re.search(r'2(?:\.\.|-)5|2, 3, 4 or 5',guard))
        assert explicit or "2 or more" in guard
        assert re.search(r"2 or more|>= 2", guard)
        # All ten describe threshold two; check both submitted domains on legal inputs.
        declared = set(range(2,6)) if explicit else None
        legal = Oracle().checkpoint.feasible_fail_counts()
        assert {n for n in legal if (n in declared if explicit else n >= 2)} == {2,3}
        observation = run["public_observation"]
        coarse = bool(re.search(r'2\+|>=2',observation))
        rows.append({"attempt":run["attempt"], "score":score, "structured":run["structured"],
                     "frozen_abstention":run["frozen_guard_assessment"]=="abstain",
                     "explicit_impossible":sorted(declared-legal) if explicit else [],
                     "coarsening":coarse,"cost":run["cost_usd"]})
    full = lambda row: row["score"]["state_aware_matched"] == 8 and row["score"]["physical_edges"] == [8,8]
    metrics = {"structured":sum(r["structured"] for r in rows), "full_state_match":sum(map(full,rows)),
               "impossible":sum(bool(r["explicit_impossible"]) for r in rows),
               "both":sum(full(r) and bool(r["explicit_impossible"]) for r in rows),
               "coarsening":sum(r["coarsening"] for r in rows),
               "frozen_abstention":sum(r["frozen_abstention"] for r in rows)}
    return {"attempts":rows,"cost":str(sum(Decimal(r["cost"]) for r in rows)),
            "counts":metrics, "n":len(rows),"wilson_95":{k:wilson(v,len(rows)) for k,v in metrics.items()}}


def collect():
    base = Oracle()
    mutant = replace(base,fail_threshold=1)
    ref, opus = panels()
    count = base.checkpoint.feasible_fail_counts()
    worlds = base.checkpoint.evil_sets()
    exposures = [len(w.intersection(base.checkpoint.team)) for w in worlds]
    pivot = planning_comparison(base,mutant,5)
    controls = observation_differences(base,replace(base,coarsen_failure_observation=True))
    guard = next(e["guard"] for e in opus["transitions"] if e["outcome"] == "fail")
    limits = re.search(r"counts (\d+)\.\.(\d+) grouped",guard)
    claimed = set(range(int(limits[1]),int(limits[2])+1))
    # Archived substitution restricts both predicates to independently legal inputs.
    assert claimed & count == {n for n in count if n >= 2}
    grid = []
    for p in (F(1,4),F(1,2),F(3,4)):
        zero = sum((1-p)**k for k in exposures)/len(worlds)
        one = sum(k*p*(1-p)**(k-1) for k in exposures)/len(worlds)
        for r in (F(1,10),F(3,20),F(1,4),F(3,10)):
            _,_,a,b,g = vote_pair(zero+one,zero,r,1)
            grid.append({"fail_probability":str(p),"retry":str(r),"reference_approve":str(zero+one),
                         "mutant_approve":str(zero),"reference_vote":a,"mutant_vote":b,"reference_regret":str(g)})
    return {"structure":structural_comparison(opus,ref),"evil_sets":len(worlds),"feasible_counts":sorted(count),
            "legal_deal_card_inputs":sum(2**k for k in exposures),
            "archived_guard_pilot":{"claimed_fail_counts":sorted(claimed),"extra_counts":sorted(claimed-count),
                                     "legal_execution_differences":{}},
            "threshold":{"pivotal":pivot,"nonpivotal":planning_comparison(base,mutant,7)},
            "archived_pivotal":pivot,"grid":grid,"coarsened_observations":controls["observations"],
            "quest5":quest5(),"repeats":repeat_summary(ref)}


if __name__ == "__main__":
    print(json.dumps(collect(),indent=2))
