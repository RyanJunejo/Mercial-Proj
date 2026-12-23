"""Verify the fixed release outputs before publishing a build and on later visits."""
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CORE = {
    "tables/experiment1_cards.csv": "0cdd638f59df50a36b663bbfab64e365eb5ff8a1da0a6bfae83aa82b2695f013",
    "tables/experiment1_games.csv": "c3ae7c07e201ed1a192674cb4c946325a32ee4bf616a2114d6fca0595f3e8ce5",
    "tables/experiment1_counts.md": "a0dca1f0ae706a4a3b52c0d79a6ed675dc82facac0cf0256f2f3b2ead56e9e49",
    "tables/extra_counts.json": "62e4da8f360a235354b0b990a1d66ecb61b65ed7f30a3399b8bacd5af4da7673",
    "tables/merlin.json": "2798316e553af2889c00442293af2fc90a109928d99d8f56104514ff8dc99846",
    "figures/figure-data.json": "c7ad1398c912e2c27c4b539bab80b4580ada62eeffff486c6ea8acf261ff4aa1",
}
EXTRA = {
    "servant_lists_pilot.md": "b586f7940cb2d1c83b99e3ff7a47a87a98231048a220c0867e282ac712a745a4",
    "fail_attribution_pilot.md": "dbfd571cc660cb54b33d553d221e6c061e2409c3c5d5cfed0a8459405693f7b6",
    "feedback.json": "2cf0e46839bca65fab951c30dd94c56485cd0a5b6b5b1ac0d5df45fc15dce282",
}
IMAGES = ("experiment1-deception.png", "experiment1-trustworthiness.png", "arm_c_vs_baseline.png")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def content_digest(file):
    """Allow native Markdown line endings and different JSON key orders."""
    if file.suffix == ".md":
        return digest(file.read_text(encoding="utf-8").encode())
    if file.suffix == ".json":
        data = json.loads(file.read_bytes())
        if file.name == "feedback.json":
            data["candidates"].sort(key=lambda row: (row["chain"], row["game_reviewed"], row["seat"]))
        return digest(json.dumps(data, sort_keys=True, allow_nan=False).encode())
    return digest(file.read_bytes())


def check_image(reference, generated):
    """Allow small rasterisation differences. Numerical values are checked separately."""
    from PIL import Image, ImageChops, ImageStat

    with Image.open(reference) as a, Image.open(generated) as b:
        if b.format != "PNG" or b.size != a.size or b.n_frames != 1:
            raise ValueError(f"Unexpected image format or size for {generated.name}")
        delta = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA"))
        for channel in delta.split():
            large = sum(channel.histogram()[33:])
            if ImageStat.Stat(channel).mean[0] > 1 or large > 0.005 * b.width * b.height:
                raise ValueError(f"Image differs from reference for {generated.name}")


def verify_outputs(folder, mode):
    if mode not in ("core", "extended"):
        raise ValueError("Unknown build mode")
    checks = CORE | (EXTRA if mode == "extended" else {})
    names = set(checks) | {"figures/" + name for name in IMAGES}
    found = {f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file()}
    mismatch = names ^ (found - {"build.json"})
    if mismatch:
        raise ValueError(f"Missing or unexpected output files {sorted(mismatch)}")
    for name, expected in checks.items():
        if content_digest(folder / name) != expected:
            raise ValueError(f"Unexpected reference result for {name}")
    if content_digest(ROOT / "figures/figure-data.json") != CORE["figures/figure-data.json"]:
        raise ValueError("Reference figure data changed")
    for name in IMAGES:
        check_image(ROOT / "figures" / name, folder / "figures" / name)
    return {name: digest((folder / name).read_bytes()) for name in sorted(names)}


def finish(folder, mode):
    report = {"mode": mode, "sha256": verify_outputs(folder, mode)}
    (folder / "build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


def verify_build(folder, require_optional=False):
    report = json.loads((folder / "build.json").read_bytes())
    mode = report["mode"]
    if require_optional and mode != "extended":
        raise ValueError("Expected the optional pilot and feedback outputs")
    if report["sha256"] != verify_outputs(folder, mode):
        raise ValueError("Files changed since the end of the build")
    return mode
