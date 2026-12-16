"""Verify the published artifact inventory."""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent

if __name__=="__main__":
    entries = {}
    for line in (HERE/"SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected,name = line.split("  ",1)
        if name in entries or hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Checksum mismatch: {name}")
        entries[name] = expected
    actual = {p.relative_to(HERE).as_posix() for p in HERE.rglob("*") if p.is_file()
              and p.name!="SHA256SUMS" and "__pycache__" not in p.parts}
    if set(entries)!=actual:
        raise ValueError("Unexpected artifact inventory")
    print(f"Verified {len(entries)} artifacts")
