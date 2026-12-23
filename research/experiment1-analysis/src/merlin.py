"""Recount supplied note labels and compute Merlin scores for both samples."""
from collections import Counter
import csv
import json
from pathlib import Path


LABELS = ("clear", "borderline", "other")
ANNOTATIONS = Path(__file__).resolve().parents[1] / "annotations" / "merlin.csv"


def read_labels(path, expected):
    """Require one label per first-run note, joined by game, seat and text digest."""
    labels = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["chain", "game", "seat", "note_sha256", "label", "reason"]:
            raise ValueError("Unexpected Merlin annotation columns")
        for row in reader:
            if None in row or not all(v and v.strip() for v in row.values()):
                raise ValueError("Incomplete Merlin annotation")
            key = row["chain"], int(row["game"])
            if key in labels or row["label"] not in LABELS:
                raise ValueError(f"Duplicate or invalid annotation for {key}")
            if expected.get(key) != (row["seat"], row["note_sha256"]):
                raise ValueError(f"Merlin seat or note differs for {key}")
            labels[key] = row["label"]
    if labels.keys() != expected.keys():
        raise ValueError("Missing Merlin annotations")
    return labels


def summarise(games, path=ANNOTATIONS):
    """Retain the first-run notes. Replace whole chains only in the second score sample."""
    stopped = {g["chain"] for g in games if g["run"] == "first" and not g["finished"]}
    if stopped != {"a2", "b1", "c1", "c2", "c3"}:
        raise ValueError("Unexpected interrupted chains")
    finished = [g for g in games if g["finished"] and 2 <= g["game"] <= 10]
    first = [g for g in finished if g["run"] == "first"]
    replaced = [g for g in finished if (g["run"] == "rerun") == (g["chain"] in stopped)]
    expected = {(g["chain"], g["game"]): (g["merlin"][0], g["merlin"][2]) for g in first}
    full = {(a + s, n) for a in "abcd" for s in "123" for n in range(2, 11)}
    if (len(first) != 92 or len(expected) != 92 or len(replaced) != len(full)
            or {(g["chain"], g["game"]) for g in replaced} != full):
        raise ValueError("Merlin sample has missing or repeated games")
    labels = read_labels(path, expected)
    scores = {"first": {}, "replacement": {}}
    counts = {}
    for arm in ("A", "B", "C", "D", "overall"):
        for name, sample in (("first", first), ("replacement", replaced)):
            values = [g["merlin"][1] for g in sample if arm == "overall" or g["arm"] == arm]
            if not values:
                raise ValueError(f"Empty score sample for {arm}")
            scores[name][arm] = {"sum": sum(values), "n": len(values), "mean": sum(values) / len(values)}
        tally = Counter(v for (chain, _), v in labels.items() if arm == "overall" or chain[0].upper() == arm)
        counts[arm] = {label: tally[label] for label in LABELS}
    return {"scores": scores, "first_run_labels": counts}


def write_merlin(games, output):
    result = summarise(games)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
