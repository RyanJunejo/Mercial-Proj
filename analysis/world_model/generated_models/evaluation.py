"""Strict parsing, phase-relative evaluation, and Graphviz rendering."""

import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from textwrap import fill

from jsonschema import Draft202012Validator

SCHEMA = json.loads(Path(__file__).with_name("model.schema.json").read_text(encoding="utf-8"))


def save(folder, name, value):
    (folder / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON property")
    return obj


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def analyze(candidate, reference):
    report = {"mechanical": {"schema_errors": [
        {"path": e.json_path, "error": e.message}
        for e in Draft202012Validator(SCHEMA).iter_errors(candidate)]}}
    mechanical = report["mechanical"]
    if mechanical["schema_errors"]:
        return report
    ids = Counter(s["id"] for s in candidate["states"])
    states = {s["id"]: s for s in candidate["states"]}
    branches = defaultdict(list)
    errors = []
    if any(n > 1 for n in ids.values()):
        errors.append("Duplicate state IDs")
    if candidate["initial"] not in states:
        errors.append("Undefined initial state")
    for edge in candidate["transitions"]:
        source, target, action = (edge[key] for key in ("source", "target", "action"))
        if source not in states or target not in states or action not in candidate["actions"]:
            errors.append(f"Undefined source, target or action: {source}/{action}/{target}")
        branches[source, action].append(edge["probability"])
    for key, values in branches.items():
        explicit = [value for value in values if value is not None]
        if explicit and (len(explicit) != len(values) or not math.isclose(sum(explicit), 1, abs_tol=1e-6)):
            errors.append(f"Incomplete or unnormalized probabilities for {key}")
    reachable = reachable_ids(candidate)
    outgoing = {s for s, _ in branches}
    for sid, state in states.items():
        if state["terminal"] and sid in outgoing:
            errors.append(f"Terminal state has outgoing transitions: {sid}")
        if sid in reachable and not state["terminal"] and sid not in outgoing:
            errors.append(f"Reachable nonterminal dead end: {sid}")
    if not any(states[s]["terminal"] for s in reachable):
        errors.append("No reachable terminal")
    mechanical.update(errors=errors, valid=not errors, unreachable=sorted(states.keys() - reachable))
    if any(n > 1 for n in ids.values()):
        report["structural"] = {"status": "skipped; duplicate state IDs make the mapping ambiguous"}
    else:
        actual, expected = signatures(candidate), signatures(reference)
        matched = actual & expected
        precision = len(matched) / len(actual) if actual else None
        recall = len(matched) / len(expected) if expected else None
        report["structural"] = {
            "mapping": "exact declared phase/action/outcome labels; branching guards/effects are separately reviewed",
            "matched": sorted(matched), "missing": sorted(expected - actual),
            "unsupported": sorted(actual - expected),
            "precision": precision, "recall": recall,
            "jaccard": len(matched) / len(actual | expected) if actual | expected else None,
            "missing_phases": sorted({s["phase"] for s in reference["states"]} -
                                     {s["phase"] for s in candidate["states"]}),
            "missing_actions": sorted({e["action"] for e in reference["transitions"]} -
                                      set(candidate["actions"])),
        }
    claimed = {tuple(sorted(p)) for p in candidate["feasible_evil_sets"]}
    correct = {tuple(p) for p in (reference["feasible_evil_sets"] or
                                  itertools.combinations(("P1", "P2", "P3", "P4", "P5"), 2))}
    report["semantic"] = {
        "initial_phase_matches": states.get(candidate["initial"], {}).get("phase") == reference["initial"],
        "missing_evil_sets": sorted(correct - claimed), "unsupported_evil_sets": sorted(claimed - correct),
        "duplicate_unordered_pairs": len(candidate["feasible_evil_sets"]) - len(claimed),
        "manual_review_pending": ["Public versus private observation attribution",
                                  "Quest thresholds, voting and terminal guards",
                                  "Role knowledge and past/current game scope",
                                  "Checkpoint fidelity and future-event leakage"],
    }
    return report


def reachable_ids(model):
    ids = {s["id"] for s in model["states"]}
    queue = [model["initial"]]
    found = set()
    while queue:
        state = queue.pop()
        if state not in ids or state in found:
            continue
        found.add(state)
        queue.extend(e["target"] for e in model["transitions"]
                     if e["source"] == state and e.get("probability") != 0)
    return found


def signatures(model):
    phases = {s["id"]: s["phase"] for s in model["states"]}
    return {(phases.get(e["source"], "<undefined>"), e["action"], e["outcome"],
             phases.get(e["target"], "<undefined>")) for e in model["transitions"]}


def render(folder, models, filename):
    from matplotlib.figure import Figure
    from matplotlib.patches import FancyArrowPatch

    figure = Figure(figsize=(8 * len(models), 7.5), layout="constrained")
    axes = figure.subplots(1, len(models), squeeze=False)[0]
    for ax, (title, model, compare, mark) in zip(axes, models):
        ax.set_title(title, fontsize=15, weight="bold")
        ax.set(xlim=(-1.55, 1.55), ylim=(-1.45, 1.45), aspect="equal")
        ax.axis("off")
        states = {s["id"]: s for s in model["states"]}
        edges = model["transitions"]
        undefined = sorted({e[k] for e in edges for k in ("source", "target")} - states.keys())
        ids = list(states) + undefined
        coordinates = {sid: (math.sin(i * math.tau / len(ids)), math.cos(i * math.tau / len(ids)))
                       for i, sid in enumerate(ids)}
        layered = not undefined and all("depth" in s["variables"] for s in states.values())
        if layered:
            layers = defaultdict(list)
            for sid, state in states.items():
                layers[state["variables"]["depth"]].append(sid)
            for depth, layer in layers.items():
                for index_in_layer, sid in enumerate(layer):
                    coordinates[sid] = (-1.1 + depth * .73,
                                        (len(layer) - 1 - 2 * index_in_layer) * .47)
        reachable = reachable_ids(model)
        branch_counts = Counter((e["source"], e["action"]) for e in edges)
        parallel = Counter((e["source"], e["target"]) for e in edges)
        seen = Counter()
        for e in edges:
            source, target = e["source"], e["target"]
            pair = source, target
            sx, sy = coordinates[source]
            tx, ty = coordinates[target]
            offset = seen[pair] - (parallel[pair] - 1) / 2
            seen[pair] += 1
            branch = branch_counts[source, e["action"]] > 1
            sig = (states.get(source, {}).get("phase", "<undefined>"), e["action"], e["outcome"],
                   states.get(target, {}).get("phase", "<undefined>"))
            color = mark if compare is not None and sig not in compare else "#45617a"
            if source == target:
                ax.annotate("", (sx+.09, sy+.025), (sx-.09, sy+.025),
                            arrowprops={"arrowstyle": "-|>", "connectionstyle": "arc3,rad=-1.5",
                                        "color": color, "linestyle": "--" if branch else "-"})
                lx, ly = sx, sy+.17+offset*.07
            else:
                bend = (.45 * offset if layered and parallel[pair] > 1 else .12 + offset * .26)
                arrow = FancyArrowPatch((sx, sy), (tx, ty), connectionstyle=f"arc3,rad={bend}",
                                        arrowstyle="-|>", mutation_scale=12, shrinkA=25, shrinkB=26,
                                        color=color, linestyle="--" if branch else "-", alpha=.8)
                ax.add_patch(arrow)
                # Put long vertical labels off the central row of node boxes.
                fraction = .65 if abs(ty-sy) > 1.3 and abs(tx-sx) < .3 else .5
                lx = sx + fraction*(tx-sx) + bend*(ty-sy)/2
                ly = sy + fraction*(ty-sy) - bend*(tx-sx)/2
                if layered and tx < sx:
                    ly -= .17
            probability = "" if e["probability"] is None else f" (p={e['probability']})"
            label = (f"{e['action']}\n{e['outcome']}" if layered else
                     fill(f"{e['action']} / {e['outcome']}{probability}", 25))
            ax.text(lx, ly, label,
                    fontsize=7, color=color, ha="center", va="center",
                    bbox={"fc": "white", "ec": "none", "alpha": .92}, parse_math=False)
        for sid, (x, y) in coordinates.items():
            state = states.get(sid)
            label = f"Undefined: {sid}"
            color = "#b91c1c"
            if state is not None:
                if layered and len(sid) > 17:
                    label = fill(sid, 22) + "\n" + state["phase"]
                else:
                    label = sid if sid == state["phase"] else f"{sid} | {state['phase']}"
                if state["terminal"]:
                    label += " [terminal]"
                if sid == model["initial"]:
                    label += " [start]"
                variables = state["variables"]
                if layered and {"quest", "leader", "successes", "failures", "rejections", "winner"} <= variables.keys():
                    label += (f"\nQ{variables['quest']} · {variables['leader']} · d{variables['depth']}"
                              f"\n{variables['successes']}S / {variables['failures']}F · {variables['rejections']} rejects"
                              f"\nWinner: {variables['winner'] or 'open'}")
                else:
                    label += chr(10) + fill(", ".join(f"{k}={v}" for k, v in variables.items()),
                                          26, max_lines=6, placeholder=" …")
                color = "#00766c" if sid == model["initial"] else "#45617a" if sid in reachable else "#888888"
            ax.text(x, y, label, ha="center", va="center", fontsize=8, color=color,
                    bbox={"boxstyle": "round,pad=.38", "fc": "#f3f7fa", "ec": color,
                          "lw": 2 if state and state["terminal"] else 1}, zorder=5, parse_math=False)
    figure.text(.5, .02, "Dashed edges: multiple outcomes for the same state and action. Full guards and effects are in JSON.",
                ha="center", fontsize=9)
    for extension in ("svg", "png"):
        figure.savefig(folder / f"{filename}.{extension}", dpi=160)


def evaluate_saved(folder):
    reference = json.loads((folder / "reference.json").read_text(encoding="utf-8"))
    render(folder, [("Rule-consistent phase reference", reference, None, "")], "reference")
    metadata_file = folder / "metadata.json"
    metadata = json.loads(metadata_file.read_text(encoding="utf-8")) if metadata_file.exists() else {}
    try:
        body = json.loads((folder / "raw-response.json").read_bytes())
        choice = body["choices"][0]
        reply = choice["message"]["content"]
        metadata.update(served_model=body.get("model"), provider=body.get("provider"),
                        usage=body.get("usage"), response_id=body.get("id"),
                        finish_reason=choice.get("finish_reason"),
                        native_finish_reason=choice.get("native_finish_reason"))
        save(folder, "metadata.json", metadata)
        if not isinstance(reply, str):
            reason = "No text completion was returned"
            save(folder, "validation.json", {
                "parse_valid": False, "reason": reason,
                "finish_reason": choice.get("finish_reason"),
                "mechanical": {"status": "failed at text extraction; schema checks unavailable"},
                "structural": {"status": "not scorable"},
                "semantic": {"status": "not scorable"},
            })
            (folder / "comparison.md").write_text(
                "# Phase transition comparison\n\n"
                "| Lane | Result |\n|---|---|\n"
                "| Mechanical | No text completion. There is no JSON candidate to validate. |\n"
                "| Structural | Unscorable. The rules reference is available separately. |\n"
                "| Semantic | Unscorable. No candidate states, transitions, or feasible sets were submitted. |\n",
                encoding="utf-8",
            )
            return
        (folder / "raw-content.txt").write_bytes(reply.encode("utf-8"))
        candidate = json.loads(reply, object_pairs_hook=unique_object, parse_constant=reject_constant)
        save(folder, "parsed-model.json", candidate)
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        save(folder, "validation.json", {"parse_valid": False, "error_type": type(exc).__name__})
        return
    report = analyze(candidate, reference)
    report["parse_valid"] = True
    save(folder, "validation.json", report)
    structural = report.get("structural", {})
    with (folder / "comparison.md").open("w", encoding="utf-8") as stream:
        stream.write("# Phase transition comparison\n\n")
        stream.write("| Assessment | Source / action / outcome / target |\n|---|---|\n")
        for category in ("matched", "missing", "unsupported"):
            for row in structural.get(category, []):
                stream.write(f"| {category} | {' / '.join(row).replace('|', '&#124;')} |\n")
        if "matched" not in structural:
            stream.write("| unavailable | Read validation.json for mapping or schema issues |\n")
    graph_schema = {
        "type": "object", "required": ["initial", "states", "transitions"],
        "properties": {key: SCHEMA["properties"][key] for key in ("initial", "states", "transitions")},
        "$defs": SCHEMA["$defs"],
    }
    if Draft202012Validator(graph_schema).is_valid(candidate) and len(
            {s["id"] for s in candidate["states"]}) == len(candidate["states"]):
        render(folder, [("Model-generated graph", candidate, None, "")], "generated")
        render(folder, [("Generated · red = unsupported", candidate, signatures(reference), "#b91c1c"),
                        ("Reference · orange = missing", reference, signatures(candidate), "#b45309")],
               "side-by-side")
