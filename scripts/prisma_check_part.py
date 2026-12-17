"""Check screening outputs against their part files.

Usage: python -I scripts/prisma_check_part.py b03 [b04_p02 ...]   (a batch, a single part, "v" for the
                                                                  validation set or "all" for every part)
Prints one line per part: OK, or what is wrong (missing or extra ids, bad keys or values).
"""
import json, re, sys
from pathlib import Path

PR = Path(__file__).resolve().parents[1] / "review" / "prisma"
PARTS, OUT = PR / "private" / "parts", PR / "screen_out"
KEYS = {"id", "decision", "reason", "kind", "family", "energy", "water", "carbon", "extremes", "validation", "note"}
FAMILIES = {"genai", "rl", "mpc_twin", "ml", "footprint", "extremes"}
REASONS = {"not_study", "not_datacenter", "no_resource", "no_ai"}
CODES = ("kind", "family", "energy", "water", "carbon", "extremes", "validation")


def check(part):
    ids = re.findall(r"^### (P\d+)", part.read_text(encoding="utf-8"), re.M)
    out = OUT / (part.stem + ".jsonl")
    if not out.exists():
        return "missing output file"
    rows, errs = [], []
    for k, ln in enumerate(out.read_text(encoding="utf-8").splitlines(), 1):
        if not ln.strip():
            continue
        try:
            d = json.loads(ln)
        except json.JSONDecodeError as e:
            errs.append(f"line {k}: bad JSON ({e})")
            continue
        rows.append(d)
        if set(d) != KEYS:
            errs.append(f"line {k}: keys {sorted(d)}")
            continue
        if d["decision"] == "include":
            if d["reason"] is not None or d["kind"] not in ("primary", "review") or d["family"] not in FAMILIES \
                    or any(d[x] not in (True, False) for x in ("energy", "water", "carbon", "extremes")):
                errs.append(f"line {k}: bad include codes {d}")
            elif not (d["energy"] or d["water"] or d["carbon"]):
                errs.append(f"line {k}: no resource coded for an include")
            elif d["kind"] == "primary" and d["validation"] not in ("field", "experiment", "none"):
                errs.append(f"line {k}: validation must be field, experiment or none for a primary study")
            elif d["kind"] == "review" and d["validation"] is not None:
                errs.append(f"line {k}: validation must be null for a review")
        elif d["decision"] == "exclude":
            if d["reason"] not in REASONS or any(d[x] is not None for x in CODES):
                errs.append(f"line {k}: bad exclude codes {d}")
        else:
            errs.append(f"line {k}: decision {d['decision']!r}")
    got = [d.get("id") for d in rows]
    if got != ids:
        miss, extra = set(ids) - set(got), set(got) - set(ids)
        errs.append(f"ids differ from the part: {len(miss)} missing {sorted(miss)[:3]}, {len(extra)} extra "
                    f"{sorted(extra)[:3]}, same order: {got == ids}")
    return "OK" if not errs else "; ".join(errs[:6])


def main():
    parts = []
    for tag in sys.argv[1:]:
        if tag == "all":
            parts += sorted(PARTS.glob("*.txt"))
        elif (PARTS / f"{tag}.txt").exists():
            parts.append(PARTS / f"{tag}.txt")
        else:
            parts += sorted(PARTS.glob(f"{tag}_p??.txt"))
    bad = 0
    for p in parts:
        res = check(p)
        bad += res != "OK"
        if res != "OK" or "all" not in sys.argv[1:]:
            print(p.stem, res)
    print(f"{len(parts) - bad} of {len(parts)} parts OK")


if __name__ == "__main__":
    main()
