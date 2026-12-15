"""Render the LessWrong diagrams from the archived checkpoint and offline results."""
import argparse
import sys
from collections import Counter
from html import escape
import json
from pathlib import Path
import re
import subprocess
from textwrap import wrap

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from reproduce import collect, panels

BLUE, RED, DARK = "#205A78", "#9B3037", "#182B36"
HEADER = '''digraph Avalon {
  graph [fontname="Arial", bgcolor="white", pad=".25", nodesep=".35", ranksep=".5"];
  node [shape=box, fontname="Arial", fontsize=11, style="rounded,filled",
        fillcolor="#EDF5F8", color="#205A78", fontcolor="#182B36", margin=".15,.09"];
  edge [fontname="Arial", fontsize=10, color="#526A76", fontcolor="#182B36", arrowsize=".7"];
'''


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def markup(title, body, width=37, color=DARK):
    lines = [f'<B>{escape(title)}</B>'] + [escape(s) for s in wrap(body, width,
                                                           break_long_words=False)]
    return '<<FONT COLOR="' + color + '">' + '<BR/>'.join(lines) + '</FONT>>'


def state_text(s):
    status = ("terminal" if s["terminal"] else "live") + (
        f"; winner fixed: {s['winner']}" if s["winner"] else "")
    return f"{s['phase']} · d{s['depth']} · Q{s['quest']} · leader {s['leader']} | " \
           f"{s['successes']}S/{s['failures']}F · rejects {s['rejections']} | {status}"


def comparison(panels):
    lines = [HEADER, '  graph [newrank=true, labelloc=t, labeljust=l, fontsize=19, '
             'label="Percival before the Quest 4 vote"];']
    for prefix, title, graph in zip(("ref", "opus"), ("Rules reference", "Archived Opus 5.5\nHighlighted guard includes impossible counts 4–5"), panels):
        lines.append(f'  subgraph cluster_{prefix} {{ label={quoted(title)}; labeljust=l; '
                     'style="rounded"; color="#C2D2DA"; margin=18; fontsize=15;')
        for state in graph["states"]:
            sid = state["id"]
            terminal = ', peripheries=2' if state["terminal"] else ''
            lines.append(f'    {prefix}_{sid} [label={markup(sid, state_text(state), 40)}{terminal}];')
        for edge in graph["transitions"]:
            flagged = prefix == "opus" and edge["action"] == "resolve" and edge["outcome"] == "fail"
            assert not flagged or "2..5" in edge["guard"]
            title = f'{edge["action"]} · {edge["outcome"]}'
            label = markup(title, edge["guard"], 34, RED if flagged else DARK)
            accent = f', color="{RED}", penwidth=2.2' if flagged else ''
            lines.append(f'    {prefix}_{edge["source"]} -> {prefix}_{edge["target"]} '
                         f'[label={label}{accent}];')
        lines.append('  }')
    for depth in range(4):
        ids = [f'{prefix}_{s["id"]}' for prefix, graph in zip(("ref", "opus"), panels)
               for s in graph["states"] if s["depth"] == depth]
        lines.append('  {rank=same; ' + '; '.join(ids) + ';}')
    return '\n'.join(lines) + '\n}\n'


def conceptual(data):
    guard = data["archived_guard_pilot"]
    legal = data["legal_deal_card_inputs"]
    changed = data["coarsened_observations"]
    assert guard["extra_counts"] == [4, 5] and guard["legal_execution_differences"] == {}
    assert data["feasible_counts"] == [0, 1, 2, 3] and legal == 232
    return HEADER + f'''
  graph [labelloc=t, labeljust=l, fontsize=18, label="Three questions about semantic errors"];
  domain [label={markup("What can occur?", f"232 legal deal/card-subset inputs; legal Fail counts: 0–3.", 53)}];
  guard [label={markup("Unreachable extra outcomes", "Archived guard adds 4–5 Fails. No legal card input can reach them.", 43, RED)}, color="{RED}", fillcolor="#FCF1F0"];
  tally [label={markup("Reachable observation change", f'Coarsen the exact failing tally to 2+. {changed} legal inputs change observations; zero successors change.', 48)}, fillcolor="#EDF5F8"];
  tested_guard [label={markup("Tested: guard-only substitution", "0 preferred-action changes in the tested pivotal and nonpivotal scenarios; unchanged values and zero reference regret.", 47)}, fillcolor="#EDF5F8"];
  tested_tally [label={markup("Tested: one-step planner", "The coarsened tally leaves values, choices and regret unchanged. The planner stops before it can use the observation.", 49)}, fillcolor="#EDF5F8"];
  unknown [label={markup("Untested", "A later decision that consumes the coarsened tally, or execution of the full generated model.", 65)}, style="rounded,dashed,filled", fillcolor="#FFF5DF", color="#86531C"];
  domain -> guard;
  domain -> tally;
  {{rank=same; guard; tally;}}
  guard -> tested_guard;
  tally -> tested_tally;
  {{rank=same; tested_guard; tested_tally;}}
  tested_guard -> unknown [style=dashed, arrowhead=none];
  tested_tally -> unknown [style=dashed, arrowhead=none];
}}
'''


def policies(replay):
    pivot = replay["archived_pivotal"]
    half = next(c for c in replay["grid"] if c["fail_probability"] == "1/2" and c["retry"] == "3/20")
    assert (half["reference_vote"], half["mutant_vote"]) == ("Approve", "Approve")
    return HEADER + f'''
  graph [labelloc=t, labeljust=l, fontsize=18, label="Quest 4 threshold change under two card policies"];
  shared [label={markup("Shared pivotal fixture", "58 equally weighted compatible Evil sets. Five other Approves; rejection payoff 3/20. Only the Quest 4 Fail threshold changes within each policy.", 73)}];
  archived [label={markup("Archived deterministic policy", "Up to two Evil Team members play Fail. Good always plays Success.", 47)}];
  independent [label={markup("Independent Fail probability 1/2", "Each Evil Team member independently plays Fail with probability 1/2. Good always plays Success.", 49)}];
  flip [label={markup(pivot["reference_action"] + " to " + pivot["candidate_action"], "Approve value: " + pivot["reference_values"]["Approve"] + " with two Fails required, " + pivot["candidate_values"]["Approve"] + " with one required. Reference regret " + pivot["reference_regret"] + ".", 47, RED)}, color="{RED}", fillcolor="#FCF1F0"];
  same [label={markup(half["reference_vote"] + " in both models", "Approve value: " + half["reference_approve"] + " with two Fails required, " + half["mutant_approve"] + " with one required. Reference regret " + half["reference_regret"] + ".", 49)}];
  shared -> archived;
  shared -> independent;
  {{rank=same; archived; independent;}}
  archived -> flip;
  independent -> same;
  {{rank=same; flip; same;}}
}}
'''


def flat(label):
    from html import unescape
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", label)).split())


def validate_dot(parsed, panels):
    nodes = {o["_gvid"]: o for o in parsed["objects"] if "nodes" not in o}
    expected_nodes = {}
    expected_edges = Counter()
    for prefix, graph in zip(("ref", "opus"), panels):
        assert len(graph["states"]) == len(graph["transitions"]) == 8
        for s in graph["states"]:
            expected_nodes[f'{prefix}_{s["id"]}'] = f'{s["id"]} {state_text(s)}'
        for e in graph["transitions"]:
            expected_edges[(f'{prefix}_{e["source"]}', f'{prefix}_{e["target"]}',
                            f'{e["action"]} · {e["outcome"]} {e["guard"]}')] += 1
    assert {o["name"]: flat(o["label"]) for o in nodes.values()} == expected_nodes
    actual = Counter((nodes[e["tail"]]["name"], nodes[e["head"]]["name"], flat(e["label"]))
                     for e in parsed["edges"])
    assert actual == expected_edges
    assert [(nodes[e["tail"]]["name"], nodes[e["head"]]["name"])
            for e in parsed["edges"] if e["color"] == RED] == [("opus_S2", "opus_S5")]
    print("Verified 16 state identities, 16 directed edges and all verbatim guards (whitespace normalized).")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--wasm-modules", type=Path, help="Directory containing the optional Node rendering packages")
    args = cli.parse_args()
    graphs = panels()
    offline = collect()
    for name, dot in (
        ("01-reference-vs-opus", comparison(graphs)),
        ("02-semantic-errors-and-decisions", conceptual(offline)),
        ("03-card-policy-comparison", policies(offline)),
    ):
        path = OUT / f"{name}.dot"
        path.write_text(dot, encoding="utf-8")
        if args.wasm_modules:
            parsed = json.loads(subprocess.check_output([
                "node", str(OUT / "render_wasm.cjs"), str(args.wasm_modules.resolve()), str(path)]))
        else:
            parsed = json.loads(subprocess.check_output(["dot", "-Tjson", str(path)]))
            for ext in ("svg", "png"):
                subprocess.run(["dot", f"-T{ext}", "-Gdpi=180", str(path),
                                "-o", str(OUT / f"{name}.{ext}")], check=True)
        if name.startswith("01"):
            validate_dot(parsed, graphs)


if __name__ == "__main__":
    main()
