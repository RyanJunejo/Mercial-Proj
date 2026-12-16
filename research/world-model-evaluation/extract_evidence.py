"""Extract numeric publication data from local frozen archives. No network calls."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


# Raw SHA-256 of the JSON Git blob contents at PR #2 commit f19876b.
# The other allowed bytes are the historical checkout receipts in evidence.json.
PR2_JSON = {
    "approved archived graph excerpts": ("percival-graphs.json", "a8ba7e551e4a42118da30d6d800fe3a59c076eec5fd88b09ee4c84723c5941ed"),
    "approved Quest 5 histograms": ("quest5-histograms.json", "b3f6d73a0637bdafadbf26e16c38939cba4120944197b3ecab4f12c9660c0bb4"),
    "approved repeat excerpts": ("opus-repeats.json", "bafe4a08dd387e121a95e07f54a56bd6a34a501c483a00a3a22e16484001e5a5"),
}


def verify_archive_bytes(path, historical, *, pinned=None):
    observed = sha256(path.read_bytes()).hexdigest()
    if observed == historical:
        return "archived checkout bytes"
    if pinned is not None and observed == pinned:
        return "pinned Git blob bytes"
    expected = f"archived {historical}"
    if pinned is not None:
        expected += f" or pinned {pinned}"
    raise SystemExit(f"Byte provenance mismatch for {path.name}: got {observed}; expected {expected}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def extract(approved_blog, *, check=False):
    dev = HERE.parent/"multicheckpoint-development-v1"
    sys.path.insert(0, str(dev))
    from continue_remaining import assemble, OUT, PILOT, SKIP
    from run_billing_pilot import score
    from report_remaining import rows
    from resume_decision_witnesses import primary

    path = HERE/"evidence.json"
    published = read(path)
    receipts = published["digests"]
    matched_path = HERE.parent/"validation-extension-v1/matched-results.json"
    for name, source in {
        "development manifest":dev/"manifest.json",
        "development reference contracts":dev/"references.json",
        "secondary freeze manifest":dev/"semantic-secondary-v1/freeze-manifest.json",
        "matched results":matched_path,
    }.items():
        verify_archive_bytes(source, receipts[name])
    for name, (filename, pinned) in PR2_JSON.items():
        representation = verify_archive_bytes(approved_blog/filename, receipts[name], pinned=pinned)
        print(f"Verified {filename}: {representation}.")

    audit, _ = assemble()
    refs = {r["id"]: r["graph"] for r in read(dev/"references.json")}
    sizes = {r["id"]: len(r["input"]["team"]) for r in read(dev/"checkpoints.json")}
    records = []
    for archived, plan in zip(rows(), audit["all_90_slots"], strict=True):
        i, cut = archived["slot"], archived["checkpoint"]
        folder = PILOT/str(i) if i in SKIP else OUT/f"{i:02}"
        request = folder/"request.json"
        assert sha256(request.read_bytes()).hexdigest() == plan["sha256"]
        assert archived["settled"]
        evaluation = score(read(folder/"response.json"), read(request)["response_format"]["json_schema"]["schema"],
                           refs[cut], sizes[cut])
        projected = evaluation.get("projected") or {}
        state = evaluation.get("state_aware") or {}
        assert projected.get("precision") == archived["projected_precision"]
        assert projected.get("recall") == archived["projected_recall"]
        assert state.get("state_aware_matched") == archived["state_aware_matched"]
        assert evaluation["schema_valid"] == archived["schema_valid"]
        assert evaluation["unscorable_reason"] == archived["state_aware_unscorable_reason"]
        records.append({
            "call":i, "checkpoint":cut, "model":archived["arm"], "pilot":i in SKIP,
            "cost_usd":archived["cost_usd"], "schema_valid":evaluation["schema_valid"],
            "projected_counts":[len(projected[k]) for k in ("matched","unsupported","missing")],
            "state_matched":state.get("state_aware_matched"),
            "state_edges":state.get("physical_edges"),
            "mechanical_flags":dict(Counter(e.split(":")[0] for e in evaluation["mechanical"]["errors"])),
        })
    fixtures = json.loads(subprocess.check_output(
        [sys.executable,"-B",str(approved_blog/"reproduce.py")]))
    matched = read(matched_path)
    matched_counts = {
        model: {
            "structured":sum(r["structured"] for r in matched["attempts"] if r["arm"]==model),
            "projected_full":sum(r["projected"] == {"precision":1.0,"recall":1.0}
                                 for r in matched["attempts"] if r["arm"]==model),
            "state_scorable":sum(r["state_aware_matches"] is not None
                                 for r in matched["attempts"] if r["arm"]==model),
            "state_full":sum(r["state_aware_matches"] is not None and
                             r["state_aware_edges"]==[r["state_aware_matches"]]*2
                             for r in matched["attempts"] if r["arm"]==model),
        } for model in ("mini","sonnet","opus")
    }
    for i in (12, 13):
        graph = json.loads(read(PILOT/str(i)/"response.json")["choices"][0]["message"]["content"])
        if i == 12:
            edges = {(e["source"],e["target"],e["action"],e["outcome"]) for e in graph["transitions"]}
            assert edges == {("S0","S1","vote","approved"),("S0","S2","vote","rejected")}
            assert [x["id"] for x in graph["states"]] == ["S0"]
        else:
            edges = {(e["action"],e["outcome"]) for e in graph["transitions"]}
            assert edges == {("joint_vote","approved"),("joint_vote","rejected"),
                             ("resolve_cards","fail"),("resolve_cards","success")}
    # Full state-aware match here means every physical edge matched in both graphs.
    result = {
        "development":records,
        "matched":matched_counts,
        "earlier":{k:fixtures[k] for k in ("structure","evil_sets","feasible_counts","legal_deal_card_inputs",
                    "archived_guard_pilot","threshold","grid","coarsened_observations","quest5")},
        "repeats":{"counts":fixtures["repeats"]["counts"],"n":fixtures["repeats"]["n"],
                   "wilson_95":fixtures["repeats"]["wilson_95"]},
        "guards":[{k:v for k,v in g.items() if k!="verbatim_guards"} for g in primary()],
        # Retain the original receipts. The observed transport bytes were
        # checked separately before any semantic recomputation.
        "digests":receipts,
    }
    serialized = json.dumps(result,indent=2,default=str)+"\n"
    if check:
        if json.loads(serialized) != published:
            raise SystemExit("Recomputed results differ from the published evidence ledger after byte provenance passed")
        print("Verified public ledger against the archived inputs without writing files.")
    else:
        path.write_text(serialized,encoding="utf-8")



if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--approved-blog",type=Path,required=True)
    cli.add_argument("--check",action="store_true",help="Compare against published ledger without writing")
    args = cli.parse_args()
    extract(args.approved_blog.resolve(),check=args.check)
