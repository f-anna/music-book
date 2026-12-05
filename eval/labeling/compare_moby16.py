"""The new encoder scores against the 16 Moby Dick passages of the SENT experiment.

The 16 passages (eval/literary-tone/tone_probe.py PASSAGES, literary-tone-eval branch) all lie in
the test book Moby Dick, so the Kaggle run scored them too, as part of the plugin segment that
contains each passage's start. This script finds those segments and computes Spearman rho of
every aggregate against the same provisional V/A/T labels (data/moby16_vat.csv, a copy of
eval/literary-tone/annotations_vat.csv: one annotator, not independent).

Caveats: a segment is not the same text as the SENT passage (it may start earlier or end
elsewhere), the quartile cuts of -low/high are pooled over all 1,089 scored segments (SENT: the
16 passages), and with 16 passages rho is uncertain by about +-0.3.

Standard library only. Usage: python3 compare_moby16.py
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "common")]
import aggregate as ag  # noqa: E402
import metrics as mt  # noqa: E402

DATA = os.environ.get("LABELING_DATA", os.path.join(HERE, "data"))

# passage -> its first words (a chapter heading or a sentence), from tone_probe.PASSAGES
PASSAGES = {
    "loomings": "CHAPTER 1. Loomings.",
    "spouter_painting": "CHAPTER 3. The Spouter-Inn.",
    "spouter_landlord": "Upon entering the place I found a number of young seamen",
    "sermon": "CHAPTER 9. The Sermon.",
    "bosom_friend": "CHAPTER 10. A Bosom Friend.",
    "cetology": "CHAPTER 32. Cetology.",
    "sunset": "CHAPTER 37. Sunset.",
    "whiteness": "CHAPTER 42. The Whiteness of the Whale.",
    "stubb_kills": "Pull up!—close to!",
    "stubb_supper": "“Cook,” said Stubb",
    "castaway": "CHAPTER 93. The Castaway.",
    "squeeze": "CHAPTER 94. A Squeeze of the Hand.",
    "coffin": "CHAPTER 110. Queequeg in His Coffin.",
    "candles": "CHAPTER 119. The Candles.",
    "symphony": "CHAPTER 132. The Symphony.",
    "catastrophe": "Almost simultaneously, with a mighty volition",
}
# SENT's rho for the same model / dimension / aggregate (RESULTS-SENT.md, 700 words)
SENT = {
    ("pert", "valence"): {"mean": 0.50, "p10": 0.43, "p90": 0.05, "-low": 0.73, "high": 0.30},
    ("pert", "arousal"): {"mean": 0.62, "p10": 0.31, "p90": 0.83, "-low": 0.24, "high": 0.71},
    ("emolit", "tension"): {"mean": 0.57, "p10": 0.18, "p90": 0.57, "-low": 0.39, "high": 0.67},
}
RUNS = [("pert", "V", "valence"), ("litbert_base", "V", "valence"), ("litbert_large", "V", "valence"),
        ("fiction_seq", "V", "valence"), ("pert", "A", "arousal"), ("emolit", "T", "tension")]


def main():
    with open(os.path.join(DATA, "segments.jsonl")) as f:
        moby = [r for r in (json.loads(line) for line in f) if r["book"] == "moby"]
    seg_of = {}
    for k, start in PASSAGES.items():
        for r in moby:
            if any(start in h for h in r["headings"]) or any(start in p for p in r["paragraphs"]):
                seg_of[k] = r["id"]
                break
    missing = [k for k in PASSAGES if k not in seg_of]
    print(f"{len(seg_of)} of {len(PASSAGES)} passages found" + (f"; missing: {missing}" if missing else ""))
    print(", ".join(f"{k}={v}" for k, v in seg_of.items()))
    keys = [k for k in PASSAGES if k in seg_of]
    with open(os.path.join(DATA, "moby16_vat.csv"), newline="") as f:
        gold = {r["passage"]: r for r in csv.DictReader(f)}

    print("\n| Model | Dim | " + " | ".join(ag.AGGS) + " |")
    print("|---|---|" + "---|" * len(ag.AGGS))
    for model, col, dim in RUNS:
        by = {}
        with open(os.path.join(DATA, "scores", f"{model}.csv"), newline="") as f:
            for r in csv.DictReader(f):
                r["kind"] = "passage"
                by.setdefault(r["segment"], []).append(r)
        cuts = ag.pooled_cuts([r for v in by.values() for r in v], col)
        y = [int(gold[k][dim]) for k in keys]
        rho = {a: mt.spearman([ag.aggregate(by[seg_of[k]], col, cuts)[a] for k in keys], y) for a in ag.AGGS}
        old = SENT.get((model, dim))
        cells = [f"{rho[a]:+.2f}" + (f" ({old[a]:+.2f})" if old else "") for a in ag.AGGS]
        print(f"| {model} | {dim} | " + " | ".join(cells) + " |")
    print("\nIn brackets: SENT on the 700-word passages.")


if __name__ == "__main__":
    main()
