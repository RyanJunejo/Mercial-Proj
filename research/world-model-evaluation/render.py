"""Rebuild public tables and Graphviz exports from the numeric evidence ledger."""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
from html import escape
import json
from pathlib import Path
from statistics import mean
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
    flags = Counter()
    for row in rows:
        flags.update(row["mechanical_flags"])
    result = [
        "# Results tables",
        "## A. Experimental inventory",
        table(["Study","Units","Result","Source"],[
            ("Original five-player comparison","Two JSON submissions and two incomplete DeepSeek attempts","Mini 20%; Opus 80% exact projected precision and recall","Main branch world-model README"),
            ("Archived ten-player Opus","One model submission","8/8 state-aware edges; 4ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ5 Fails admitted outside support","PR #2 graph excerpts"),
            ("Opus repeats",f"{data['repeats']['n']} submissions on one cut",f"{rc['full_state_match']}/10 full; {rc['impossible']}/10 explicit impossible counts; {rc['both']}/10 both; {rc['coarsening']}/10 preliminary coarsening labels; all parser abstentions","PR #2 repeat excerpts"),
            ("Matched Percival generations","10 attempts per model, one shared cut",
             "; ".join(f"{m} {v['structured']}/10 schema-valid, {v['projected_full']}/10 full projected, "
                       f"{v['state_full']}/{v['state_scorable']} full state-aware" if v['state_scorable'] else
                       f"{m} {v['structured']}/10 schema-valid, {v['projected_full']}/10 full projected, all state-aware unscorable"
                       for m,v in data["matched"].items()),"Archived matched-results.json"),
            ("Synthetic Quest 4","One state plus vote and policy sensitivity","See H","PR #2 offline oracle and planner"),
            ("Quest 5 observation loss","Five locked cuts plus P5/P8 feasibility pilot","See I","PR #2 anonymous histograms; local pilot"),
            ("D01ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œD06","90 generations","See BÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œG","Recomputed from frozen development archives"),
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
        "## E. State-aware exact agreement",
        table(["Group","Full / scorable","Unscorable / all"],[(k,f"{f}/{n}",f"{u}/{len(v)}")
              for k,v in {**groups,**by_cut}.items() for *_,f,n,u in [summarize(v)]]),
        "## F. Mechanical diagnostics",
        table(["Flag","Occurrences","Outputs flagged / 90"],
              [(k,v,f"{sum(k in x['mechanical_flags'] for x in rows)}/90") for k,v in sorted(flags.items())]),
        "Counts reflect frozen checker flags. An output can trigger multiple flags or flag multiple edges.",
        "## G. Observed guards, isolated checks",
        table(["Call","Checkpoint","Impossible counts","Reachable change","Primary votes","Primary regret","Sensitivity flips / settings"],
              [(g["slot"],g["checkpoint"],", ".join(map(str,g["impossible_asserted_counts"])),
                g["reachable_membership_changed"],g["primary"]["reference_vote"]+" ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ "+g["primary"]["candidate_vote"],
                g["primary"]["regret"],f"{g['grid_vote_flips']}/{g['grid_pairs']}") for g in data["guards"]]),
        "The fixed planner also showed zero regret across those settings. The overlapping success/failure guard in call 56 is outside this deterministic splice.",
        "## H. Synthetic Quest 4 threshold intervention",
        table(["Fixture","Reference Approve / Reject","Mutant Approve / Reject","Vote","Reference regret"],
              [(k," / ".join(v["reference_values"].values())," / ".join(v["candidate_values"].values()),
                v["reference_action"]+" ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ "+v["candidate_action"],v["reference_regret"]) for k,v in threshold.items()]),
        f"Independent-card policy grid: {sum(x['reference_vote']!=x['mutant_vote'] for x in earlier['grid'])}/{len(earlier['grid'])} flips. "
        "These cells reuse the same state. The archived pivotal comparison used deterministic cap-two Evil play.",
        "## I. Quest 5 information ablation",
        table(["Cut","Compatible worlds","Approve value","Reject value","Vote","Regret"],
              [(k,f"{v['exact']['world_count']} ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ {v['candidate']['world_count']}",
                f"{v['exact']['values']['Approve']} ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ {v['candidate']['values']['Approve']}",
                f"{v['exact']['values']['Reject']} ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ {v['candidate']['values']['Reject']}",
                v['exact']['vote']+" ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ "+v['candidate']['vote'],v['reference_regret'])
               for k,v in earlier["quest5"]["primary"].items()]),
        "The 20 locked sensitivity pairs in the histogram fixture preserved the selected vote and zero regret. "
        "Earlier separate feasibility pilot: P5 support 61 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 66 with Approve preserved and zero regret; P8 control 34 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ 34. "
        "Only the later five-cut arithmetic is reproduced by the anonymous histogram fixture.",
        "## J. Limits and validation",
        table(["Evidence","Current limit","Needed"],
              [("D01ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œD06","Six purposive cuts, five draws per model per cut","New checkpoint sampling frame"),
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
    graph("02-d01-local-equivalence",r'''rankdir=LR;
    subgraph cluster_reference { label="Reference"; r0 [label="Ballot"]; r1 [label="Cards"]; r2 [label="Next proposal"]; r3 [label="Claims ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· +1 Success"]; r4 [label="Claims ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· +1 Fail"];
      r0 -> r1 [label="vote ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â°Ãƒâ€šÃ‚Â¥6 Approves"]; r0 -> r2 [label="vote ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â°Ãƒâ€šÃ‚Â¤5 Approves"]; r1 -> r3 [label="resolve ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· 0 Fails"]; r1 -> r4 [label="resolve ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· 1ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ2 Fails"]; }
    subgraph cluster_candidate { label="D01 Sonnet calibration example"; c0 [label="Ballot"]; c1 [label="Cards"]; c2 [label="Next proposal"]; c3 [label="Claims ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· +1 Success"]; c4 [label="Claims ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· +1 Fail"];
      c0 -> c1 [label="joint_vote ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â°Ãƒâ€šÃ‚Â¥6 Approves"]; c0 -> c2 [label="joint_vote ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â°Ãƒâ€šÃ‚Â¤5 Approves"]; c1 -> c3 [label="resolve_cards ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· 0 Fails"]; c1 -> c4 [label="resolve_cards ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· 1ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ2 Fails"]; }
    r0 -> c0 [style=invis,weight=0];''')
    graph("03-d01-undefined-endpoints",r'''rankdir=LR;
      n [label="S0 ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· declared ballot state"]; a [label="S1 ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· undeclared", style=dashed,color="#a54216"];
      b [label="S2 ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· undeclared", style=dashed,color="#a54216"];
      n -> a [label="vote ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· approved",color="#a54216"]; n -> b [label="vote ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â· rejected",color="#a54216"];''')
    fill = []
    for c in CUTS:
        cells = [summarize([x for x in rows if x["checkpoint"]==c and x["model"]==m]) for m in MODELS]
        fill.append([c,*(f"P {p:.0%} ({pn}) | R {r:.0%} ({rn})" for p,pn,r,rn,*_ in cells)])
    graph("04-projected-recall",html_table(["Exact projected P / R",*MODELS.values()],fill))
    graph("05-state-aware",html_table(["Model","Full / scorable","Unscorable / all"],
          [(MODELS[m],f"{f}/{n}",f"{u}/30") for m in MODELS for *_,f,n,u in
           [summarize([x for x in rows if x["model"]==m])]]))
    earlier = data["earlier"]
    graph("06-reachability",f'''
      start [label="Archived Percival checkpoint\\n{earlier['legal_deal_card_inputs']} legal deal/card inputs"];
      guard [label="Observed guard admits 4ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ5 Fails\\nUnreachable on legal inputs", fillcolor="#fae9db", color="#a54216"];
      tally [label="Coarsen a public Fail tally to 2+\\n{earlier['coarsened_observations']} reachable observations change"];
      planner [label="Isolated guard: no change in vote or regret"];
      limit [label="Next claim lacks a planner objective"];
      start -> guard; start -> tally; guard -> planner; tally -> limit;''')
    piv = earlier["threshold"]["pivotal"]
    half = next(x for x in earlier["grid"] if x["fail_probability"]=="1/2" and x["retry"]=="3/20")
    graph("07-synthetic-threshold",html_table(["Quest 4 card policy","Two-Fail reference","One-Fail mutant","Reference regret"],[
        ("Deterministic cap-two",piv["reference_action"],piv["candidate_action"],piv["reference_regret"]),
        ("Independent Fail probability 1/2",half["reference_vote"],half["mutant_vote"],half["reference_regret"])]))
    graph("08-quest5",html_table(["Cut","Exact worlds","Success-only worlds","Vote","Regret"],
          [(k,v["exact"]["world_count"],v["candidate"]["world_count"],v["exact"]["vote"]+" ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ "+v["candidate"]["vote"],
            v["reference_regret"]) for k,v in earlier["quest5"]["primary"].items()]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wasm-modules",type=Path)
    options = parser.parse_args()
    data = json.loads((HERE/"evidence.json").read_text(encoding="utf-8"))
    make_tables(data)
    make_graphs(data)
    for source in sorted((HERE/"figures").glob("*.dot")):
        if options.wasm_modules:
            subprocess.run(["node",str(HERE/"render_wasm.cjs"),str(options.wasm_modules.resolve()),str(source)],
                           stdout=subprocess.DEVNULL,check=True)
            continue
        for ext in ("svg","png"):
            subprocess.run(["dot","-Gdpi=144","-T"+ext,str(source),"-o",str(source.with_suffix("."+ext))],check=True)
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
