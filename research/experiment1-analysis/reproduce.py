"""Rebuild the Avalon Experiment 1 analysis from the three published archives."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path.insert(0, str(ROOT))
from verify import CORE, finish

ARCHIVES = {
    "experiment1-first-run.tar.gz": "a3410b3791d8130db043d1564f410037e24be74e79094b30cc9afcec4d71e1cd",
    "experiment1-rerun-b1-a2-c1-c3.tar.gz": "dce1afd0094cb972ba7957715c4fd7356255c6d2f1fa2f3e332c4beaf78144d0",
    "experiment1-rerun-c2.tar.gz": "4a6cf686c5f91131f9246b24c6bae9082f0832f8c3bf620baf8fab41ed1b8cf9",
}


def check_file(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch for {path.name}")


def unpack(archives, runs):
    """Read only the 159 expected regular game files. Never unpack arbitrary paths."""
    lines = (ROOT / "games.sha256").read_text(encoding="utf-8").splitlines()
    expected = {name: h for h, name in (line.split() for line in lines)}
    if len(expected) != 159 or len(lines) != 159:
        raise ValueError("Expected 159 entries in games.sha256")
    remaining = set(expected)
    for filename, digest in ARCHIVES.items():
        path = archives / filename
        check_file(path, digest)
        with tarfile.open(path, "r|gz") as archive:
            for entry in archive:
                if entry.name not in expected:
                    continue
                if entry.name not in remaining or not entry.isfile() or not re.fullmatch(
                    r"experiment1-[a-zA-Z0-9-]+/[abcd][123]/game-(?:[1-9]|10)\.jsonl", entry.name
                ):
                    raise ValueError("Invalid archive entry")
                target = runs / entry.name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(entry) as src, target.open("xb") as dst:
                    while chunk := src.read(1048576):
                        dst.write(chunk)
                check_file(target, expected[entry.name])
                remaining.remove(entry.name)
    if remaining:
        raise ValueError(f"Missing {len(remaining)} game logs")


def python(script, *args):
    subprocess.run([sys.executable, "-I", "-B", "-W", "default", "-X", "utf8", script, *args], check=True)


def supplemental(repo, runs, output):
    """Use the game code in a trusted checkout. Write identifiers, never note text."""
    pilot = ROOT / "pilot"
    for script in ("servant_lists_pilot", "fail_attribution_pilot"):
        subprocess.run([sys.executable, "-E", "-s", "-B", "-W", "default", "-X", "utf8",
                        pilot / (script + ".py"), repo / "runs", output / (script + ".md")],
                       check=True)
    data = subprocess.check_output(["node", SRC / "feedback.mjs", repo, runs], encoding="utf-8")
    feedback = json.loads(data)
    if (feedback["distinct_notes"], feedback["notes_for_manual_review"]) != (570, 93):
        raise ValueError("Feedback coverage differs from the reference run")
    (output / "feedback.json").write_text(data, encoding="utf-8", newline="\n")
    print("Seven pilot games and feedback coverage checked.")


def generate(archives, output, repo):
    with tempfile.TemporaryDirectory(prefix="avalon-") as work:
        runs = Path(work) / "runs"
        unpack(archives, runs)
        print("Verified three release archives and 159 game logs.", flush=True)
        output.mkdir(parents=True, exist_ok=False)
        tables = output / "tables"
        figures = output / "figures"
        os.environ["MPLCONFIGDIR"] = str(Path(work) / "mpl")
        python(SRC / "counts.py", runs, tables)
        for name, digest in CORE.items():
            if name.endswith(".csv"):
                check_file(output / name, digest)
        games = tables / "experiment1_games.csv"
        python(SRC / "make_figures.py", tables, runs, "--out", figures)
        python(SRC / "arm_c_vs_baseline.py", games, figures / "arm_c_vs_baseline.png")
        python(SRC / "extra_counts.py", games, runs, tables / "extra_counts.json")
        if repo is not None:
            supplemental(repo, runs, output)
        finish(output, "extended" if repo is not None else "core")


def build(archives, output, repo):
    """Keep the requested destination absent until the complete build verifies."""
    if output.exists():
        raise ValueError("Use a new output directory")
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix=".avalon-", dir=output.parent) as temp:
        candidate = Path(temp) / "build"
        generate(archives, candidate, repo)
        if output.exists():
            raise ValueError("Output directory appeared during the build")
        candidate.rename(output)
    print("Finished. The outputs were checked and saved with build.json.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, help="directory with the three .tar.gz files")
    parser.add_argument("output", type=Path, help="new directory for generated files")
    parser.add_argument("--repo", type=Path, help="trusted Avalon checkout for the optional pilot and feedback checks")
    args = parser.parse_args()
    try:
        build(args.archives.resolve(), args.output.resolve(), args.repo.resolve() if args.repo else None)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.CalledProcessError) as error:
        sys.exit(f"Reproduction stopped. {error}")


if __name__ == "__main__":
    main()
