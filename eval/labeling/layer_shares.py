"""How often each music-engine layer would sound on the Qwen labels (docs/zene-hangolas.md, #16).

The layer thresholds of packages/music-engine/src/mapping.ts, restated in label units (1..5), are
counted over every labelled segment: the label distribution is skewed (T4 and A3-4 dominate), so a
threshold on the label grid can make a "climax" layer sound in most of a book. Keep RULES in sync
with mapping.ts.

    python eval/labeling/layer_shares.py [scores.csv ...]

Default input: data/scores/qwen3-4b.csv (gold) and qwen3-4b-demo.csv (whole demo books). A segment
labelled in both files is counted once (the demo row wins: same prompt, whole-book run).
"""

import collections
import csv
import sys
from pathlib import Path

HERE = Path(__file__).parent
DEFAULT = [HERE / "data/scores/qwen3-4b.csv", HERE / "data/scores/qwen3-4b-demo.csv"]

# label units: v, a, t in 1..5
RULES = {
    "old": {
        "drone": lambda v, a, t: t >= 2,
        "tritone": lambda v, a, t: t >= 3,
        "minor 9th": lambda v, a, t: t >= 4,
        "pedal": lambda v, a, t: t >= 4,
        "ostinato": lambda v, a, t: t >= 4,
        "pulse": lambda v, a, t: max(a, t) >= 4,
        "pulse 1/4": lambda v, a, t: max(a, t) >= 5,
        "arp 1/8+": lambda v, a, t: a >= 3,
        "arp 1/16": lambda v, a, t: a >= 4,
    },
    "new": {
        "drone": lambda v, a, t: t >= 3,
        "tritone": lambda v, a, t: t >= 4,
        "minor 9th": lambda v, a, t: t >= 5,
        "pedal": lambda v, a, t: t >= 5,
        "ostinato": lambda v, a, t: t >= 5,
        "pulse": lambda v, a, t: (a + t) / 2 >= 4,
        "pulse 1/4": lambda v, a, t: (a + t) / 2 >= 4.5,
        "arp 1/8+": lambda v, a, t: a >= 4,
        "arp 1/16": lambda v, a, t: a >= 5,
    },
}


def load(paths):
    rows = {}
    for p in paths:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            if r["valence"]:
                rows[r["segment"]] = (r["book"], int(r["valence"]), int(r["arousal"]), int(r["tension"]))
    return list(rows.values())


def main():
    rows = load([Path(p) for p in sys.argv[1:]] or DEFAULT)
    books = collections.defaultdict(list)
    for r in rows:
        books[r[0]].append(r)
    groups = [("ALL", rows)] + sorted(books.items())

    print(f"{len(rows)} segments\n")
    print(f"{'':14}" + "".join(f"{'V' + str(i):>6}" for i in range(1, 6)))
    for k, name in ((1, "V"), (2, "A"), (3, "T")):
        c = collections.Counter(r[k] for r in rows)
        print(f"{name:14}" + "".join(f"{100 * c[i] / len(rows):5.0f}%" for i in range(1, 6)))

    for rule, layers in RULES.items():
        print(f"\n{rule}: share of segments where the layer sounds")
        print(f"{'':14}" + "".join(f"{g[:11]:>12}" for g, _ in groups))
        for layer, on in layers.items():
            cells = [sum(on(*r[1:]) for r in rs) / len(rs) for _, rs in groups]
            print(f"{layer:14}" + "".join(f"{100 * x:11.0f}%" for x in cells))
    print("\nn" + " " * 13 + "".join(f"{len(rs):>12}" for _, rs in groups))


if __name__ == "__main__":
    main()
