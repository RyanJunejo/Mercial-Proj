"""Rebuild public tables and Graphviz exports from the numeric evidence ledger."""
import argparse
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import hashlib
from html import escape
import json
from pathlib import Path
from statistics import mean
from fsm_figures import write_comparisons, validate_layout
import subprocess

HERE = Path(__file__).resolve().parent
MODELS = {"mini":"GPT-4.1 Mini","sonnet":"Claude Sonnet 5.5","opus":"Claude Opus 5.5"}
CUTS = tuple(f"D{i:02}" for i in range(1,7))


def table(columns, rows):
    return "\n".join(["| "+" | ".join(columns)+" |",
                      "| "+" | ".join(["---"]*len(columns))+" |",
                      *("| "+" | ".join(map(str,row))+" |" for row in rows)])


def summarize(rows):
    p, r = [], []
    for x in rows:
        m, extra, missing = x["projected_counts"]
        if m + extra:
            p.append(m/(m+extra))
        if m + missing:
            r.append(m/(m+missing))
    scorable = [x for x in rows if x["state_matched"] is not None]
    full = sum(x["state_edges"] == [x["state_matched"]]*2 for x in scorable)
    return mean(p), len(p), mean(r), len(r), full, len(scorable), len(rows)-len(scorable)


def exploratory_retry(q5):
    exact = Fraction(q5["exact"]["values"]["Approve"])
    coarse = Fraction(q5["candidate"]["values"]["Approve"])
    retry = (exact + coarse) / 2
    assert exact > retry > coarse
    return retry, exact - retry


def make_tables(data):
    rows = data["development"]
    earlier = data["earlier"]
    by_model = {m:[x for x in rows if x["model"]==m] for m in MODELS}
    by_cut = {c:[x for x in rows if x["checkpoint"]==c] for c in CUTS}
    metrics = lambda groups: [(k,f"{p:.1%} ({pn})",f"{r:.1%} ({rn})")
                              for k,v in groups.items()
                              for p,pn,r,rn,*_ in [summarize(v)]]
    groups = {MODELS[m]:v for m,v in by_model.items()}
    groups["All"] = rows
    rc = data["repeats"]["counts"]
    threshold = earlier["threshold"]
    retry, regret = exploratory_retry(earlier["quest5"]["primary"]["Q5-01"])
    flags = Counter()
    for row in rows:
        flags.update(row["mechanical_flags"])
    result = [
        "# Results tables",
        "## A. Experimental inventory",
        table(["Study","Units","Result","Source"],[
            ("Original five-player comparison","Two JSON submissions and two incomplete DeepSeek attempts","Mini 20%; Opus 80% exact projected precision and recall","Main branch world-model README"),
            ("Archived ten-player Opus","One model submission","8/8 state-aware edges; 4-5 Fails admitted outside support","PR #2 graph excerpts"),
            ("Opus repeats",f"{data['repeats']['n']} submissions on one cut",f"{rc['full_state_match']}/10 full; {rc['impossible']}/10 explicit impossible counts; {rc['both']}/10 both; {rc['coarsening']}/10 preliminary coarsening labels; all parser abstentions","PR #2 repeat excerpts"),
            ("Matched Percival generations","10 attempts per model, one shared cut",
             "; ".join(f"{m} {v['structured']}/10 schema-valid, {v['projected_full']}/10 full projected, "
                       f"{v['state_full']}/{v['state_scorable']} full state-aware exact edge agreement" if v['state_scorable'] else
                       f"{m} {v['structured']}/10 schema-valid, {v['projected_full']}/10 full projected, all state-aware unscorable"
                       for m,v in data["matched"].items()),"Archived matched-results.json"),
            ("Synthetic Quest 4","One state plus vote and policy sensitivity","See H","PR #2 offline oracle and planner"),
            ("Quest 5 observation loss","Five locked cuts plus P5/P8 feasibility pilot","See I","PR #2 anonymous histograms; local pilot"),
            ("D01-D06","90 generations","See B-G","Recomputed from frozen development archives"),
            ("Natural held-out validation","Zero executed","No held-out accuracy available","Separate sealed protocol"),
        ]),
        "## B. Completion",
        table(["Checkpoint",*MODELS.values()],[(c,*(f"{sum(r['model']==m for r in v)}/5" for m in MODELS)) for c,v in by_cut.items()]),
        f"Schema-valid: {sum(x['schema_valid'] for x in rows)}/{len(rows)}. Additional spend: "
        f"${sum(Decimal(x['cost_usd']) for x in rows if not x['pilot'])}; the three D01 pilot calls are excluded from that subtotal.",
        "## C. Projected exact agreement by model",
        table(["Model","Mean precision (n)","Mean recall (n)","Settled cost, USD"],
              [(*row,str(sum(Decimal(x["cost_usd"]) for x in groups[row[0]]))) for row in metrics(groups)]),
        "## D. Projected exact agreement by checkpoint",
        table(["Checkpoint","Mean precision (n)","Mean recall (n)"],metrics(by_cut)),
        "C and D report unweighted means of per-output ratios from [the ledger](evidence.json). "
        "Precision excludes empty generated projections. Recall includes all outputs with a defined reference denominator. "
        "Repeated generations share a checkpoint and the checkpoint sample was purposive.",
        "## E. Full state-aware exact edge agreement",
        table(["Group","Full / scorable","Full / all","Unscorable / all"],[(k,f"{f}/{n}",f"{f}/{len(v)}",f"{u}/{len(v)}")
              for k,v in {**groups,**by_cut}.items() for *_,f,n,u in [summarize(v)]]),
        "Full edge-multiset agreement does not check initial pointers, reachability, or complete graph correctness.",
        "## F. Mechanical diagnostics",
        table(["Flag","Occurrences","Outputs flagged / 90"],
              [(k,v,f"{sum(k in x['mechanical_flags'] for x in rows)}/90") for k,v in sorted(flags.items())]),
        "Counts reflect frozen checker flags. An output can trigger multiple flags or flag multiple edges.",
        "## G. Observed guards, isolated checks",
        table(["Call","Checkpoint","Impossible counts","Reachable change","Primary votes","Primary regret","Sensitivity flips / settings"],
              [(g["slot"],g["checkpoint"],", ".join(map(str,g["impossible_asserted_counts"])),
                g["reachable_membership_changed"],g["primary"]["reference_vote"]+" to "+g["primary"]["candidate_vote"],
                g["primary"]["regret"],f"{g['grid_vote_flips']}/{g['grid_pairs']}") for g in data["guards"]]),
        "All seven selected failure predicates agreed with the reference on every input in the respective legal card generator. The fixed planner gave zero regret for those isolated substitutions across the settings in the frozen local manifest. At call 56, after approval a legal all-Success card vector has zero Fails and satisfies a generated failure condition, while the reference succeeds. The generated success guard requires P1 to play Success, but P1 is off the team. The tally conditions overlap only if that phrase is treated as incidental. Call 56 was excluded from the isolated-guard splice. There was no recorded planner execution or measured downstream decision consequence for this call.",
        "## H. Synthetic Quest 4 threshold intervention",
        table(["Fixture","Reference Approve / Reject","Mutant Approve / Reject","Vote","Reference regret"],
              [(k," / ".join(v["reference_values"].values())," / ".join(v["candidate_values"].values()),
                v["reference_action"]+" to "+v["candidate_action"],v["reference_regret"]) for k,v in threshold.items()]),
        f"Independent-card policy grid: {sum(x['reference_vote']!=x['mutant_vote'] for x in earlier['grid'])}/{len(earlier['grid'])} flips. "
        "These cells reuse the same state. The archived pivotal comparison used deterministic cap-two Evil play.",
        "## I. Quest 5 information ablation",
        table(["Cut","Compatible worlds","Approve value","Reject value","Vote","Regret"],
              [(k,f"{v['exact']['world_count']} to {v['candidate']['world_count']}",
                f"{v['exact']['values']['Approve']} to {v['candidate']['values']['Approve']}",
                f"{v['exact']['values']['Reject']} to {v['candidate']['values']['Reject']}",
                v['exact']['vote']+" to "+v['candidate']['vote'],v['reference_regret'])
               for k,v in earlier["quest5"]["primary"].items()]),
        "The 20 locked sensitivity pairs in the histogram fixture preserved the selected vote and zero regret. "
        "Earlier separate feasibility pilot: P5 support 61 to 66 with Approve preserved and zero regret; P8 control 34 to 34. "
        "Only the later five-cut arithmetic is reproduced by the anonymous histogram fixture.",
        (f"**Exploratory Q5-01 counterexample (outside the locked analysis).** With five other Approves, independent half-Fail play and retry {retry}, "
         f"the same ablation changes Approve to Reject with reference regret {regret}. "
         "The retry midpoint was chosen after inspection to demonstrate policy dependence."),
        "## J. Limits and validation",
        table(["Evidence","Current limit","Needed"],
              [("D01-D06","Six purposive cuts, five draws per model per cut","New checkpoint sampling frame"),
               ("Semantic flags","Single-review interpretation and mechanical evidence","Two independent readers and adjudication"),
               ("Decision effects","Isolated guard substitutions and synthetic perturbations","Typed executable full-graph semantics and additional decision objectives"),
               ("Natural validation","Unexecuted","Independent sign-off and separate approval"),
               ("Public reproduction","Derived ledger and scoped examples","Controlled source archive for full raw-to-score replay")]),
    ]
    (HERE/"TABLES.md").write_text("\n\n".join(result)+"\n",encoding="utf-8")


def graph(name, body):
    path = HERE/"figures"/(name+".dot")
    path.write_text('digraph G { graph [bgcolor="white", pad=.20, nodesep=.38, ranksep=.5];\n'
                    'node [shape=box, style="rounded,filled", fillcolor="#e8f1f9", color="#235789", '
                    'fontname="Arial", fontsize=13, margin=".18,.12"]; edge [color="#36566b", fontname="Arial", fontsize=12];\n'
                    +body+"\n}\n",encoding="utf-8")


def html_table(labels, rows):
    heading = "".join(f'<TD BGCOLOR="#dbeaf7"><B>{escape(str(v))}</B></TD>' for v in labels)
    body = "".join("<TR>"+"".join(f'<TD ALIGN="LEFT">{escape(str(v))}</TD>' for v in r)+"</TR>" for r in rows)
    return f'node [shape=plain]; table [label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="8"><TR>{heading}</TR>{body}</TABLE>>];'


def make_graphs(data):
    rows = data["development"]
    write_comparisons(HERE/"figures")
    fill = []
    for c in CUTS:
        cells = [summarize([x for x in rows if x["checkpoint"]==c and x["model"]==m]) for m in MODELS]
        fill.append([c,*(f"P {p:.0%} ({pn}) | R {r:.0%} ({rn})" for p,pn,r,rn,*_ in cells)])
    graph("04-projected-recall",html_table(["Exact projected P / R (macro means)",*MODELS.values()],fill))
    graph("05-state-aware",html_table(["Exact edge agreement","Full / scorable","Full / all","Unscorable / all"],
          [(label,f"{f}/{n}",f"{f}/{len(group)}",f"{u}/{len(group)}")
           for label,group in [(MODELS[m],[x for x in rows if x["model"]==m]) for m in MODELS]+[("All",rows)]
           for *_,f,n,u in [summarize(group)]]))
    earlier = data["earlier"]
    graph("06-reachability",f'''
      start [label="Archived Percival checkpoint\\n{earlier['legal_deal_card_inputs']} legal deal/card inputs"];
      guard [label="Observed guard admits 4-5 Fails\\nUnreachable on legal inputs", fillcolor="#fae9db", color="#a54216"];
      tally [label="Tally-only intervention: coarsen to 2+\\n{earlier['coarsened_observations']} reachable observations change"];
      planner [label="Isolated guard: no change in vote or regret"];
      limit [label="Next claim lacks a planner objective"];
      start -> guard; start -> tally; guard -> planner; tally -> limit;''')
    piv = earlier["threshold"]["pivotal"]
    half = next(x for x in earlier["grid"] if x["fail_probability"]=="1/2" and x["retry"]=="3/20")
    graph("07-synthetic-threshold",html_table(["Quest 4 card policy","Two-Fail reference","One-Fail mutant","Reference regret"],[
        ("Deterministic cap-two",piv["reference_action"],piv["candidate_action"],piv["reference_regret"]),
        ("Independent Fail probability 1/2",half["reference_vote"],half["mutant_vote"],half["reference_regret"])]))
    graph("08-quest5",html_table(["Cut","Exact worlds","Success-only worlds","Vote","Regret","Action values"],
          [(k,v["exact"]["world_count"],v["candidate"]["world_count"],v["exact"]["vote"]+" to "+v["candidate"]["vote"],
            v["reference_regret"],"Changed" if v["exact"]["values"] != v["candidate"]["values"] else "Same")
           for k,v in earlier["quest5"]["primary"].items()]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wasm-modules",type=Path,required=True)
    options = parser.parse_args()
    data = json.loads((HERE/"evidence.json").read_text(encoding="utf-8"))
    make_tables(data)
    make_graphs(data)
    for source in sorted((HERE/"figures").glob("*.dot")):
        layout = json.loads(subprocess.check_output(
            ["node",str(HERE/"render_wasm.cjs"),str(options.wasm_modules.resolve()),str(source)]))
        model = {"02-d01-local-equivalence":"sonnet","03-d01-undefined-endpoints":"mini"}.get(source.stem)
        if model:
            validate_layout(layout,model)
    files = sorted(p for p in HERE.rglob("*") if p.is_file() and p.name!="SHA256SUMS" and "__pycache__" not in p.parts)
    for path in files:
        if path.suffix != ".png":
            raw = path.read_bytes()
            normalized = raw.replace(b"\r\n", b"\n")
            if normalized != raw:
                path.write_bytes(normalized)
    (HERE/"SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(HERE).as_posix()}\n" for p in files),encoding="utf-8",newline=chr(10))


if __name__ == "__main__":
    main()
