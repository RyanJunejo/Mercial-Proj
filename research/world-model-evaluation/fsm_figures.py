"""Draw FSM comparisons from narrowly scoped, archived transition fields."""
from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D01 = json.loads((HERE/"d01-figure-graphs.json").read_text(encoding="utf-8"))
CONDITIONS = {
    "approved":"At least 6 Approves",
    "rejected":"Fewer than 6 Approves",
    "success":"0 Fail cards",
    "fail":"1 or 2 Fail cards",
}


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def panel(key, title):
    graph = D01[key]
    prefix = key + "_"
    states = {s["id"]:s for s in graph["states"]}
    lines = [f'subgraph cluster_{key} {{ label={quoted(title)}; labelloc=t; color="#ccd9e3";']
    for sid,s in states.items():
        label = (f'{sid} | {s["phase"].title()}\nQ{s["quest"]} / depth {s["depth"]} / leader {s["leader"]}\n'
                 f'{s["successes"]} Success / {s["failures"]} Fail / {s["rejections"]} rejected')
        initial = ', penwidth=2.4' if sid==graph["initial"] else ''
        lines.append(f'{prefix}{sid} [label={quoted(label)}{initial}];')
    missing = sorted({e[k] for e in graph["transitions"] for k in ("source","target")}-states.keys())
    for sid in missing:
        lines.append(f'{prefix}{sid} [label={quoted(sid+" (undefined endpoint)")},'
                     'shape=box, style="dashed,rounded", color="#a44217"];')
    for e in graph["transitions"]:
        color = "#a44217" if missing else "#24746a" if key=="sonnet" else "#235789"
        style = "dashed" if missing else "solid"
        label = f'{e["action"]} / {e["outcome"]}\n{CONDITIONS[e["outcome"]]}'
        tooltip = f'Guard: {e["guard"]}\nEffect: {e["effect"]}'
        lines.append(f'{prefix}{e["source"]} -> {prefix}{e["target"]} '
                     f'[label={quoted(label)}, tooltip={quoted(tooltip)},'
                     f'color="{color}", fontcolor="{color}", style={style}];')
    return "\n".join(lines+["}"])


def write_comparisons(figures):
    for model,name in [("sonnet","02-d01-local-equivalence"),("mini","03-d01-undefined-endpoints")]:
        subtitle = ("Teal: candidate edges with different action labels" if model=="sonnet"
                    else "Orange dashes: undefined targets, drawn as placeholders")
        parts = [
            'digraph G {',
            f'graph [newrank=true, labelloc=b, label={quoted("Blue: reference    |    "+subtitle)}, '
            'fontname="Arial", fontsize=13, pad=.20, ranksep=.9, nodesep=.35, bgcolor="white"];',
            'node [shape=box, style="rounded,filled", fillcolor="#eef5fa", color="#235789", '
            'fontname="Arial", fontsize=13, width=1.9, margin=".15,.1"];',
            'edge [fontname="Arial", fontsize=12, arrowsize=.77];',
            panel("reference","Rules reference"),
            panel(model, f'D01 {model.title()} submission (call {13 if model=="sonnet" else 12})'
                  + (" (initial pointer ballot is undefined)" if model=="mini" else "")),
            "{rank=same; reference_start; " + ("mini_S0" if model=="mini" else "sonnet_s0") + ";}",
            '}',
        ]
        (figures/(name+".dot")).write_text("\n".join(parts)+"\n",encoding="utf-8")


def validate_layout(layout, model):
    """Check emitted directed edges and verbatim guard/effect tooltips."""
    nodes = {obj["_gvid"]:obj for obj in layout["objects"] if "nodes" not in obj}
    expected_nodes = set()
    expected_edges = Counter()
    for key in ("reference",model):
        graph = D01[key]
        expected_nodes.update(f'{key}_{s["id"]}' for s in graph["states"])
        for e in graph["transitions"]:
            start,end=(f"{key}_{e[k]}" for k in ("source","target"))
            expected_nodes.update((start,end))
            detail=f'Guard: {e["guard"]}\\nEffect: {e["effect"]}'
            expected_edges[(start,end,detail)] += 1
    assert {n["name"] for n in nodes.values()} == expected_nodes
    actual = Counter((nodes[e["tail"]]["name"],nodes[e["head"]]["name"],e["tooltip"])
                     for e in layout["edges"])
    assert actual == expected_edges
